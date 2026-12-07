"""ZarinPal GraphQL refunds with local idempotency and explicit reconciliation."""
from __future__ import annotations

import logging
from decimal import Decimal

import httpx
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from urllib.parse import urlparse
from djmoney.money import Money

from catalog.models import Order, Payment, Refund
from catalog.services.payments.gateways.zarinpal import (
    GatewayAmountError,
    ZarinPalClient,
)

logger = logging.getLogger(__name__)


class RefundError(ValueError):
    """Raised when a refund cannot safely be requested or reconciled."""


class RefundConfigurationError(RefundError):
    """Raised before an outbound refund request can be sent."""


class RefundRejectedError(RefundError):
    """Raised when the provider explicitly rejects a refund mutation."""


class RefundService:
    CREATE_MUTATION = """
    mutation AddRefund($session_id: ID!, $amount: BigInteger!, $description: String) {
      resource: AddRefund(
        session_id: $session_id,
        amount: $amount,
        description: $description
      ) {
        id
        amount
        timeline { refund_amount refund_time refund_status }
      }
    }
    """
    RETRIEVE_QUERY = """
    query GetRefund($id: ID!) {
      refund: GetRefund(id: $id) { id amount status created_at description }
    }
    """

    @staticmethod
    def _graphql(query: str, variables: dict) -> dict:
        token = str(getattr(settings, "ZARINPAL_ACCESS_TOKEN", "") or "").strip()
        if not token:
            raise RefundConfigurationError("ZARINPAL_ACCESS_TOKEN is not configured.")
        url = str(getattr(
            settings, "ZARINPAL_GRAPHQL_URL",
            "https://next.zarinpal.com/api/v4/graphql/",
        )).strip()
        parsed_url = urlparse(url)
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise RefundConfigurationError("ZARINPAL_GRAPHQL_URL must be an HTTPS URL.")
        timeout = float(getattr(settings, "ZARINPAL_GRAPHQL_TIMEOUT", 15))
        response = httpx.post(
            url,
            json={"query": query, "variables": variables},
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            timeout=httpx.Timeout(timeout, connect=min(5.0, timeout)),
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise RefundError("ZarinPal returned an invalid refund response.")
        if payload.get("errors"):
            raise RefundRejectedError("ZarinPal rejected the refund request.")
        return payload.get("data") or {}

    @classmethod
    def request(cls, *, payment_id: str, amount: Decimal, reason: str, requested_by=None,
                idempotency_key: str = "") -> Refund:
        amount = Decimal(str(amount))
        if amount <= 0:
            raise RefundError("Refund amount must be greater than zero.")
        reason = reason.strip()[:500]
        if not reason:
            raise RefundError("A refund reason is required.")
        idempotency_key = idempotency_key.strip()
        if idempotency_key and not (8 <= len(idempotency_key) <= 32):
            raise RefundError("The refund idempotency key must contain 8–32 characters.")

        with transaction.atomic():
            payment_ref = Payment.objects.only("order_id").get(payment_id=payment_id)
            order = Order.objects.select_for_update().get(pk=payment_ref.order_id)
            payment = Payment.objects.select_for_update().get(pk=payment_ref.pk)
            if idempotency_key:
                existing = Refund.objects.filter(idempotency_key=idempotency_key).first()
                if existing:
                    if existing.payment_id != payment.pk:
                        raise RefundError("This refund request key has already been used for another payment.")
                    return existing
            if payment.status != Payment.Status.SUCCESS:
                raise RefundError("Only a successfully verified, not-yet-fully-refunded payment can be refunded.")
            if payment.payment_method != Payment.PaymentMethod.ZARINPAL:
                raise RefundError("Automatic refunds are currently available only for ZarinPal payments.")
            if not payment.session_id:
                raise RefundError(
                    "This payment has no ZarinPal session ID. Add the transaction session ID "
                    "to the payment record before requesting a refund."
                )
            if str(payment.amount.currency) not in {"IRR", "IRT"}:
                raise RefundError("The configured ZarinPal refund flow supports IRR and IRT only.")
            active = payment.refunds.filter(status__in=(
                Refund.Status.REQUESTED, Refund.Status.PROCESSING, Refund.Status.UNKNOWN,
            )).exists()
            if active:
                raise RefundError(
                    "A refund for this payment is already pending or has an unknown outcome. Reconcile it first."
                )
            successful = sum(
                (row.amount.amount for row in payment.refunds.filter(
                    status=Refund.Status.SUCCEEDED
                )), Decimal("0")
            )
            remaining = payment.amount.amount - successful
            if amount > remaining:
                raise RefundError(f"Refund exceeds the remaining refundable amount ({remaining}).")
            try:
                ZarinPalClient.amount_to_gateway_units(amount, str(payment.amount.currency))
            except GatewayAmountError as exc:
                raise RefundError(str(exc)) from exc
            refund = Refund.objects.create(
                order=order,
                payment=payment,
                amount=Money(amount, payment.amount.currency),
                reason=reason,
                requested_by=requested_by,
                **({"idempotency_key": idempotency_key} if idempotency_key else {}),
                status=Refund.Status.REQUESTED,
            )

        return cls._submit(refund.pk)

    @classmethod
    def _submit(cls, refund_pk: int) -> Refund:
        refund = Refund.objects.select_related("payment", "order").get(pk=refund_pk)
        try:
            data = cls._graphql(cls.CREATE_MUTATION, {
                "session_id": refund.payment.session_id,
                "amount": int(refund.amount.amount),
                "description": f"Refund for order {refund.order.order_id}: {refund.reason}"[:250],
            })
            result = data.get("resource") or data.get("AddRefund") or {}
            if not isinstance(result, dict) or not result.get("id"):
                raise RefundError("ZarinPal accepted no identifiable refund reference.")
            timeline = result.get("timeline")
            state = "PROCESSING"
            if isinstance(timeline, dict):
                state = cls._normalize_status(timeline.get("refund_status"))
            return cls._save_provider_result(
                refund_pk, result, state,
                provider_reference=str(result.get("id", "")),
            )
        except httpx.TimeoutException:
            return cls._mark_unknown(refund_pk, "Refund request timed out; verify it in the ZarinPal portal.")
        except httpx.TransportError:
            return cls._mark_unknown(refund_pk, "Refund transport outcome is unknown; do not submit it again.")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code >= 500:
                return cls._mark_unknown(refund_pk, "ZarinPal returned a server error during refund creation.")
            return cls._mark_failed(
                refund_pk,
                f"ZarinPal rejected the refund request (HTTP {exc.response.status_code}).",
            )
        except RefundConfigurationError as exc:
            return cls._mark_failed(refund_pk, str(exc))
        except RefundRejectedError as exc:
            return cls._mark_failed(refund_pk, str(exc))
        except RefundError as exc:
            # A malformed response after submission is ambiguous; the provider
            # may already have created the refund, so never retry it blindly.
            return cls._mark_unknown(refund_pk, str(exc))
        except (ValueError, TypeError):
            return cls._mark_unknown(refund_pk, "ZarinPal returned an unreadable refund response.")

    @classmethod
    def reconcile(cls, refund_pk: int) -> Refund:
        refund = Refund.objects.select_related("payment", "order").get(pk=refund_pk)
        if not refund.provider_reference:
            raise RefundError(
                "This refund has no provider reference. Reconcile it in the ZarinPal merchant portal before taking further action."
            )
        try:
            data = cls._graphql(cls.RETRIEVE_QUERY, {"id": refund.provider_reference})
            result = data.get("refund") or data.get("GetRefund") or {}
            if not isinstance(result, dict):
                return cls._mark_unknown(refund_pk, "Provider reconciliation returned an invalid response.")
            state = cls._normalize_status(result.get("status"))
            return cls._save_provider_result(refund_pk, result, state)
        except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError):
            return cls._mark_unknown(refund_pk, "Refund status could not be reconciled; outcome remains unknown.")
        except RefundError as exc:
            return cls._mark_unknown(refund_pk, str(exc))

    @staticmethod
    def _normalize_status(value) -> str:
        normalized = str(value or "").strip().upper()
        if normalized in {"SUCCESS", "SUCCESSFUL", "SUCCEEDED", "COMPLETED", "PAID", "DONE"}:
            return Refund.Status.SUCCEEDED
        if normalized in {"FAILED", "REJECTED", "CANCELED", "CANCELLED"}:
            return Refund.Status.FAILED
        return Refund.Status.PROCESSING

    @classmethod
    def _save_provider_result(
        cls,
        refund_pk: int,
        response: dict,
        status: str,
        provider_reference: str = "",
    ) -> Refund:
        with transaction.atomic():
            reference = Refund.objects.only("order_id", "payment_id").get(pk=refund_pk)
            Order.objects.select_for_update().get(pk=reference.order_id)
            payment = Payment.objects.select_for_update().get(pk=reference.payment_id)
            refund = Refund.objects.select_for_update().get(pk=refund_pk)
            refund.status = status
            if provider_reference:
                refund.provider_reference = provider_reference[:120]
            refund.provider_response = response if isinstance(response, dict) else {}
            if status in {Refund.Status.SUCCEEDED, Refund.Status.FAILED}:
                refund.processed_at = timezone.now()
            refund.failure_reason = "" if status != Refund.Status.FAILED else "The provider reported that the refund failed."
            refund.save(update_fields=[
                "status", "provider_reference", "provider_response", "processed_at",
                "failure_reason", "modified",
            ])
            cls._refresh_financial_status(refund.payment_id)
            return refund

    @staticmethod
    def _mark_unknown(refund_pk: int, reason: str) -> Refund:
        with transaction.atomic():
            refund = Refund.objects.select_for_update().get(pk=refund_pk)
            refund.status = Refund.Status.UNKNOWN
            refund.failure_reason = reason[:2000]
            refund.save(update_fields=["status", "failure_reason", "modified"])
            return refund

    @staticmethod
    def _mark_failed(refund_pk: int, reason: str) -> Refund:
        with transaction.atomic():
            refund = Refund.objects.select_for_update().get(pk=refund_pk)
            refund.status = Refund.Status.FAILED
            refund.failure_reason = reason[:2000]
            refund.processed_at = timezone.now()
            refund.save(update_fields=["status", "failure_reason", "processed_at", "modified"])
            return refund

    @staticmethod
    def _refresh_financial_status(payment_id: int) -> None:
        payment = Payment.objects.select_for_update().get(pk=payment_id)
        refunded = sum((row.amount.amount for row in payment.refunds.filter(
            status=Refund.Status.SUCCEEDED
        )), Decimal("0"))
        if refunded >= payment.amount.amount:
            payment.status = Payment.Status.REFUNDED
            payment.refunded_at = timezone.now()
            payment.save(update_fields=["status", "refunded_at", "modified"])
        order = Order.objects.select_for_update().get(pk=payment.order_id)
        successful_payments = list(
            order.payments.filter(
                status__in=(Payment.Status.SUCCESS, Payment.Status.REFUNDED)
            )
        )
        if not successful_payments:
            return
        total_paid = sum((item.amount.amount for item in successful_payments), Decimal("0"))
        total_refunded = sum((refund.amount.amount for refund in Refund.objects.filter(
            order=order, status=Refund.Status.SUCCEEDED
        )), Decimal("0"))
        if total_refunded <= 0:
            return
        if total_refunded >= total_paid:
            order.refund_status = Order.RefundStatus.REFUNDED
            order.status = Order.Status.REFUNDED
            order.save(update_fields=["refund_status", "status", "modified"])
        else:
            order.refund_status = Order.RefundStatus.PARTIALLY_REFUNDED
            order.save(update_fields=["refund_status", "modified"])
