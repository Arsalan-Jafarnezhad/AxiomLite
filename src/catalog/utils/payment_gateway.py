"""Compatibility facade for payment routing and ZarinPal utilities.

New checkout code should use ``catalog.services.payments`` directly. These
helpers remain available for older Catalog integrations.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.http import HttpRequest

from catalog.constants import is_zarinpal_currency
from catalog.services.payments.gateways.zarinpal import ZarinPalClient


@dataclass(frozen=True, slots=True)
class PaymentRoute:
    use_zarinpal: bool
    redirect_url: str = ""

    @property
    def use_internal(self) -> bool:
        return not self.use_zarinpal


def resolve_payment_route(currency_code: str, payment_id: str = "") -> PaymentRoute:
    if is_zarinpal_currency(currency_code):
        return PaymentRoute(use_zarinpal=True)
    raise ValueError(
        f"No payment gateway is configured for currency {currency_code!r}. "
        "The obsolete shop:payment-internal route is not available in AxiomLite."
    )


def payment_request(amount, description, callback_url, request: HttpRequest) -> dict[str, Any]:
    user = request.user
    metadata = {
        "mobile": str(getattr(user, "phone_number", "") or getattr(user, "mobile", "") or ""),
        "email": str(getattr(user, "email", "") or ""),
    }
    try:
        result = ZarinPalClient().request_payment(
            amount=amount.amount if hasattr(amount, "amount") else amount,
            currency=str(amount.currency) if hasattr(amount, "currency") else "IRR",
            description=description,
            callback_url=callback_url,
            metadata=metadata,
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": result.ok,
        "http_status": result.http_status,
        "result_status": result.code,
        "authority": result.authority,
        "url": result.redirect_url,
        "redirect_url": result.redirect_url,
        "response": result.raw,
        "error": result.error,
    }


def payment_verify(amount, authority: str) -> dict[str, Any]:
    currency = str(amount.currency) if hasattr(amount, "currency") else "IRR"
    value = amount.amount if hasattr(amount, "amount") else amount
    try:
        result = ZarinPalClient().verify_payment(
            amount=value, currency=currency, authority=authority
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc)}
    return {
        "ok": result.http_status == 200 or result.ok,
        "http_status": result.http_status,
        "result_status": result.code,
        "is_verified": result.ok,
        "already_verified": result.already_verified,
        "transaction_id": result.transaction_id,
        "response": result.raw,
        "error": result.error,
    }
