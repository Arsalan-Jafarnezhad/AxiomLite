"""Payment orchestration and idempotent order finalization."""
from __future__ import annotations

import json
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from djmoney.money import Money

from catalog.models import Order, Payment, StockReservation, OffCode
from catalog.services.inventory import commit_order_reservations
from catalog.services.notifications import queue_order_notification
from catalog.services.payments.gateways.zarinpal import (
    GatewayAmountError,
    GatewayConfigurationError,
    GatewayResult,
    ZarinPalClient,
)

logger = logging.getLogger(__name__)


def _serialize_gateway_response(payload: dict | None) -> str:
    """Persist useful gateway diagnostics without card or credential data."""
    if not isinstance(payload, dict):
        return "{}"
    safe_payload = dict(payload)
    data = safe_payload.get("data")
    if isinstance(data, dict):
        safe_data = dict(data)
        for sensitive_key in ("card_pan", "card_hash", "merchant_id", "mobile", "email"):
            safe_data.pop(sensitive_key, None)
        safe_payload["data"] = safe_data
    safe_payload.pop("merchant_id", None)
    return json.dumps(safe_payload, ensure_ascii=False, default=str)


class PaymentServiceError(RuntimeError):
    """Raised when a payment cannot be initiated safely."""


class PaymentService:
    @staticmethod
    def _metadata(request, order: Order) -> dict[str, str]:
        user = request.user
        mobile = getattr(user, "phone_number", "") or getattr(user, "mobile", "") or ""
        email = getattr(user, "email", "") or ""
        metadata = {"order_id": order.order_id}
        if mobile:
            metadata["mobile"] = str(mobile)
        if email:
            metadata["email"] = str(email)
        return metadata

    @classmethod
    def initiate(cls, payment: Payment, request) -> GatewayResult:
        if payment.status != Payment.Status.INITIATING:
            raise PaymentServiceError("This payment attempt is not eligible for initiation.")
        callback_url = request.build_absolute_uri(reverse("catalog:zarinpal-callback"))
        try:
            client = ZarinPalClient()
            result = client.request_payment(
                amount=payment.amount.amount,
                currency=str(payment.amount.currency),
                description=payment.description,
                callback_url=callback_url,
                metadata=cls._metadata(request, payment.order),
            )
        except (GatewayConfigurationError, GatewayAmountError) as exc:
            cls._record_initiation_failure(payment.pk, str(exc), uncertain=False)
            return GatewayResult(ok=False, error=str(exc))

        with transaction.atomic():
            locked = Payment.objects.select_for_update().get(pk=payment.pk)
            locked.payment_request_time = timezone.now()
            if result.ok:
                locked.authority = result.authority
                locked.status = Payment.Status.PENDING
                locked.gateway_response = _serialize_gateway_response(result.raw)
                ttl = int(getattr(settings, "CATALOG_PAYMENT_TTL_MINUTES", 20))
                locked.expires_at = timezone.now() + timedelta(minutes=ttl)
                locked.failure_reason = ""
                locked.gateway_error_code = ""
                locked.gateway_error_message = ""
            else:
                locked.gateway_response = _serialize_gateway_response(result.raw)
                locked.gateway_error_code = str(result.code or "")
                locked.gateway_error_message = result.error[:2000]
                locked.failure_reason = result.error[:2000]
                locked.status = Payment.Status.UNKNOWN if result.uncertain else Payment.Status.FAILED
                if not result.uncertain:
                    locked.failed_at = timezone.now()
            locked.save(update_fields=[
                "payment_request_time", "authority", "status", "gateway_response",
                "expires_at", "failure_reason", "gateway_error_code",
                "gateway_error_message", "failed_at", "modified",
            ])
        logger.info(
            "Payment initiation completed: payment_id=%s order_id=%s status=%s code=%s",
            payment.payment_id, payment.order.order_id, locked.get_status_display(), result.code,
        )
        return result

    @staticmethod
    def _record_initiation_failure(payment_id, reason: str, *, uncertain: bool) -> None:
        with transaction.atomic():
            payment = Payment.objects.select_for_update().get(pk=payment_id)
            payment.status = Payment.Status.UNKNOWN if uncertain else Payment.Status.FAILED
            payment.failure_reason = reason[:2000]
            payment.gateway_error_message = reason[:2000]
            if not uncertain:
                payment.failed_at = timezone.now()
            payment.save(update_fields=["status", "failure_reason", "gateway_error_message", "failed_at", "modified"])

    @classmethod
    def handle_callback(cls, *, status: str, authority: str) -> dict:
        if not authority:
            return {"ok": False, "state": "invalid", "message": "Payment reference is missing."}
        payment = Payment.objects.select_related("order", "order__off_code").filter(authority=authority).first()
        if payment is None:
            return {"ok": False, "state": "invalid", "message": "Payment reference was not found."}

        if payment.status == Payment.Status.SUCCESS:
            return {"ok": True, "state": "success", "payment": payment, "already_processed": True}

        if str(status).upper() != "OK":
            with transaction.atomic():
                locked = Payment.objects.select_for_update().get(pk=payment.pk)
                if locked.status not in {Payment.Status.SUCCESS, Payment.Status.EXPIRED}:
                    locked.status = Payment.Status.CANCELLED
                    locked.cancelled_at = timezone.now()
                    locked.gateway_error_message = "Customer cancelled or gateway returned Status=NOK."
                    locked.save(update_fields=["status", "cancelled_at", "gateway_error_message", "modified"])
            return {"ok": False, "state": "cancelled", "payment": payment}

        verifiable_statuses = {
            Payment.Status.PENDING,
            Payment.Status.UNKNOWN,
            Payment.Status.FAILED,
            Payment.Status.CANCELLED,
            Payment.Status.EXPIRED,
        }
        if payment.status not in verifiable_statuses:
            return {"ok": False, "state": "not_payable", "payment": payment}

        try:
            client = ZarinPalClient()
            result = client.verify_payment(
                amount=payment.amount.amount,
                currency=str(payment.amount.currency),
                authority=authority,
            )
        except (GatewayConfigurationError, GatewayAmountError) as exc:
            # A local configuration/amount problem prevents verification; it
            # cannot establish that the customer was not charged. Keep the
            # outcome UNKNOWN so inventory is not released automatically.
            cls._mark_verification_problem(payment.pk, str(exc), uncertain=True)
            return {"ok": False, "state": "pending", "payment": payment, "message": str(exc)}

        with transaction.atomic():
            # Keep lock acquisition order consistent with order-expiry and staff
            # fulfilment operations: Order first, then Payment, then reservations.
            order = Order.objects.select_for_update().get(pk=payment.order_id)
            locked = Payment.objects.select_for_update().get(pk=payment.pk)
            locked.verification_attempted_at = timezone.now()
            locked.gateway_response = _serialize_gateway_response(result.raw)
            locked.gateway_error_code = str(result.code or "")
            locked.gateway_error_message = result.error[:2000]

            if locked.status == Payment.Status.SUCCESS:
                return {"ok": True, "state": "success", "payment": locked, "already_processed": True}

            if not result.ok or not result.transaction_id:
                # A definitive verification failure remains retryable through
                # the gateway callback while its authority is retained. An
                # uncertain response is reconciled by the periodic task.
                locked.status = Payment.Status.UNKNOWN if result.uncertain else Payment.Status.FAILED
                locked.failure_reason = result.error[:2000]
                if not result.uncertain:
                    locked.failed_at = timezone.now()
                locked.save(update_fields=[
                    "status", "verification_attempted_at", "gateway_response",
                    "gateway_error_code", "gateway_error_message", "failure_reason",
                    "failed_at", "modified",
                ])
                return {"ok": False, "state": "pending" if result.uncertain else "failed", "payment": locked}

            previous_order_status = order.status
            locked.status = Payment.Status.SUCCESS
            locked.transaction_id = result.transaction_id
            locked.paid_at = timezone.now()
            locked.verified_at = timezone.now()
            locked.failure_reason = ""
            locked.save(update_fields=[
                "status", "transaction_id", "paid_at", "verified_at", "failure_reason",
                "verification_attempted_at", "gateway_response", "gateway_error_code",
                "gateway_error_message", "modified",
            ])

            if previous_order_status == Order.Status.PENDING_PAYMENT:
                order.mark_as_paid()
                commit_order_reservations(order)
                if order.off_code_id:
                    OffCode.objects.filter(pk=order.off_code_id).update(usages=models_f("usages") + 1)
                expected_items = order.items.count()
                committed_items = order.stock_reservations.filter(
                    status=StockReservation.Status.COMMITTED
                ).count()
                needs_review = committed_items != expected_items
                if needs_review:
                    locked.gateway_error_message = (
                        "Payment succeeded, but not all stock reservations could be committed; "
                        "manual fulfilment review is required."
                    )
                    locked.save(update_fields=["gateway_error_message", "modified"])
                transaction.on_commit(
                    lambda order_pk=order.pk: queue_order_notification(order_pk, "payment_success")
                )
                from catalog.services.invoices import issue_paid_invoice_after_commit
                transaction.on_commit(
                    lambda order_pk=order.pk: issue_paid_invoice_after_commit(order_pk)
                )
            elif previous_order_status == Order.Status.PAID:
                # A further successful attempt after the order is already paid
                # may represent a second charge. Do not fulfil or deduct twice.
                needs_review = True
                locked.gateway_error_message = (
                    "Additional successful payment attempt for an already-paid order; "
                    "manual refund review is required."
                )
                locked.save(update_fields=["gateway_error_message", "modified"])
            else:
                # A delayed gateway callback can arrive after local cancellation
                # or expiry. Record the verified receipt, but never resurrect a
                # cancelled order or re-consume stock automatically.
                needs_review = True
                locked.gateway_error_message = (
                    "Payment verified after the order entered a terminal state; "
                    "manual reconciliation/refund review is required."
                )
                locked.save(update_fields=["gateway_error_message", "modified"])

            logger.info(
                "Payment verified: payment_id=%s order_id=%s code=%s needs_review=%s",
                locked.payment_id, order.order_id, result.code, needs_review,
            )
            return {
                "ok": True,
                "state": "success",
                "payment": locked,
                "already_verified": result.already_verified,
                "needs_review": needs_review,
            }

    @staticmethod
    def _mark_verification_problem(payment_id, reason: str, *, uncertain: bool) -> None:
        with transaction.atomic():
            payment = Payment.objects.select_for_update().get(pk=payment_id)
            payment.status = Payment.Status.UNKNOWN if uncertain else Payment.Status.FAILED
            payment.verification_attempted_at = timezone.now()
            payment.failure_reason = reason[:2000]
            payment.gateway_error_message = reason[:2000]
            if not uncertain:
                payment.failed_at = timezone.now()
            payment.save(update_fields=[
                "status", "verification_attempted_at", "failure_reason",
                "gateway_error_message", "failed_at", "modified",
            ])


def models_f(field_name: str):
    from django.db.models import F
    return F(field_name)
