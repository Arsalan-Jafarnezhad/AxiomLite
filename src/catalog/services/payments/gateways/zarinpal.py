"""ZarinPal v4 HTTP adapter.

This module contains gateway protocol details only. It does not know about
Django models, orders, inventory, coupons, or request/response views.
"""
from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

import httpx
from django.conf import settings

from catalog.constants import (
    zarinpal_request_url,
    zarinpal_start_pay_url,
    zarinpal_verify_url,
)

logger = logging.getLogger(__name__)


class GatewayConfigurationError(RuntimeError):
    """Raised when required ZarinPal settings are missing or invalid."""


class GatewayAmountError(ValueError):
    """Raised when an amount cannot be represented in the selected currency."""


@dataclass(frozen=True, slots=True)
class GatewayResult:
    ok: bool
    code: int | None = None
    authority: str | None = None
    transaction_id: str | None = None
    already_verified: bool = False
    redirect_url: str | None = None
    http_status: int | None = None
    error: str = ""
    raw: dict[str, Any] | None = None
    uncertain: bool = False


class ZarinPalClient:
    """Synchronous HTTPX adapter for ZarinPal's v4 request/verify API."""

    def __init__(self) -> None:
        sandbox_setting = getattr(settings, "ZARINPAL_SANDBOX", None)
        if sandbox_setting is None:
            if not getattr(settings, "DEBUG", False):
                raise GatewayConfigurationError(
                    "ZARINPAL_SANDBOX must be explicitly configured when DEBUG is False."
                )
            self.sandbox = True
        else:
            self.sandbox = self._setting_bool("ZARINPAL_SANDBOX", default=False)
        self.merchant_id = str(getattr(settings, "ZARINPAL_MERCHANT_ID", "") or "").strip()
        try:
            self.timeout = float(getattr(settings, "ZARINPAL_TIMEOUT", 10))
        except (TypeError, ValueError) as exc:
            raise GatewayConfigurationError("ZARINPAL_TIMEOUT must be a valid number.") from exc

    @staticmethod
    def _setting_bool(name: str, default: bool) -> bool:
        value = getattr(settings, name, default)
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"1", "true", "yes", "on"}:
                return True
            if normalized in {"0", "false", "no", "off"}:
                return False
        raise GatewayConfigurationError(f"{name} must be a valid boolean setting.")

    def _validate_configuration(self) -> None:
        if not self.merchant_id:
            raise GatewayConfigurationError("ZARINPAL_MERCHANT_ID is not configured.")
        if not math.isfinite(self.timeout) or self.timeout <= 0:
            raise GatewayConfigurationError("ZARINPAL_TIMEOUT must be a finite number greater than zero.")

    @property
    def start_pay_base_url(self) -> str:
        return zarinpal_start_pay_url()

    @staticmethod
    def _endpoint_url(endpoint: str) -> str:
        if endpoint == "request.json":
            return zarinpal_request_url()
        if endpoint == "verify.json":
            return zarinpal_verify_url()
        raise GatewayConfigurationError("Unsupported ZarinPal API operation.")

    @staticmethod
    def amount_to_gateway_units(amount: Decimal, currency: str) -> int:
        """Convert the app's stored Money amount to ZarinPal integer units.

        The app's amount is already expressed in the currency code attached to
        the Money value. IRR remains Rial; IRT remains Toman. No implicit x10
        or /10 conversion is performed. Fractional sub-units are rejected.
        """
        currency_code = str(currency).upper()
        if currency_code not in {"IRR", "IRT"}:
            raise GatewayAmountError(f"ZarinPal does not support {currency_code} in this store.")
        decimal_amount = Decimal(str(amount))
        if decimal_amount <= 0:
            raise GatewayAmountError("Payment amount must be greater than zero.")
        if decimal_amount != decimal_amount.to_integral_value():
            raise GatewayAmountError(
                f"{currency_code} gateway amounts must be whole numbers; received {decimal_amount}."
            )
        return int(decimal_amount)

    def _post(self, endpoint: str, payload: dict[str, Any]) -> tuple[int | None, dict[str, Any] | None, str, bool]:
        self._validate_configuration()
        try:
            response = httpx.post(
                self._endpoint_url(endpoint),
                json=payload,
                headers={"Accept": "application/json", "Content-Type": "application/json"},
                timeout=httpx.Timeout(self.timeout, connect=min(5.0, self.timeout)),
            )
        except (
            httpx.ConnectError,
            httpx.ConnectTimeout,
            httpx.PoolTimeout,
    ) as exc:
            logger.warning(
                "ZarinPal connection could not be established (%s): %s: %s",
                endpoint,
                type(exc).__name__,
                exc,
                exc_info=True,
            )
            return (
                None,
                None,
                "Could not establish a connection to ZarinPal.",
                False,
            )
        except httpx.TimeoutException as exc:
            logger.warning(
                "ZarinPal request timed out (%s): %s",
                endpoint,
                type(exc).__name__,
            )
            return None, None, "Gateway request timed out; outcome is unknown.", True
        except httpx.TransportError as exc:
            logger.warning("ZarinPal transport failure (%s): %s", endpoint, exc.__class__.__name__)
            return None, None, "Unable to reach the payment gateway; outcome is unknown.", True

        try:
            body = response.json()
        except ValueError:
            return response.status_code, None, "Gateway returned a non-JSON response; outcome is unknown.", True
        if not isinstance(body, dict):
            return response.status_code, None, "Gateway returned an invalid response structure; outcome is unknown.", True
        if response.is_error:
            uncertain = response.status_code >= 500
            return response.status_code, body, f"Gateway HTTP error ({response.status_code}).", uncertain
        return response.status_code, body, "", False

    @staticmethod
    def _error_from_body(body: dict[str, Any] | None) -> tuple[int | None, str]:
        if not body:
            return None, "Invalid gateway response."
        errors = body.get("errors")
        if isinstance(errors, dict):
            return errors.get("code"), str(errors.get("message") or "Gateway rejected the request.")
        if isinstance(errors, list) and errors:
            first = errors[0]
            if isinstance(first, dict):
                return first.get("code"), str(first.get("message") or "Gateway rejected the request.")
        data = body.get("data")
        if isinstance(data, dict):
            return data.get("code"), str(data.get("message") or "Gateway rejected the request.")
        return None, "Gateway rejected the request."

    def request_payment(
        self,
        *,
        amount: Decimal,
        currency: str,
        description: str,
        callback_url: str,
        metadata: dict[str, str] | None = None,
    ) -> GatewayResult:
        gateway_amount = self.amount_to_gateway_units(amount, currency)
        parsed_callback = urlparse(callback_url)
        if parsed_callback.scheme not in {"http", "https"} or not parsed_callback.netloc:
            raise GatewayConfigurationError("The ZarinPal callback URL must be an absolute HTTP(S) URL.")
        if not self.sandbox and parsed_callback.scheme != "https":
            raise GatewayConfigurationError("Production ZarinPal callbacks must use HTTPS.")
        payload: dict[str, Any] = {
            "merchant_id": self.merchant_id,
            "amount": gateway_amount,
            "currency": str(currency).upper(),
            "description": description[:500],
            "callback_url": callback_url,
        }
        clean_metadata = {key: value for key, value in (metadata or {}).items() if value}
        if clean_metadata:
            payload["metadata"] = clean_metadata

        status, body, error, uncertain = self._post("request.json", payload)
        if error:
            return GatewayResult(ok=False, http_status=status, error=error, raw=body, uncertain=uncertain)
        data = body.get("data") if body else None
        code = data.get("code") if isinstance(data, dict) else None
        authority = data.get("authority") if isinstance(data, dict) else None
        if code != 100 or not authority:
            error_code, message = self._error_from_body(body)
            # A nominal success without an authority cannot be safely retried;
            # the gateway may have opened a transaction despite malformed data.
            uncertain = code == 100 and not authority
            return GatewayResult(
                ok=False, code=error_code or code, http_status=status,
                error=message, raw=body, uncertain=uncertain,
            )
        return GatewayResult(
            ok=True,
            code=code,
            authority=str(authority),
            redirect_url=f"{self.start_pay_base_url}{authority}",
            http_status=status,
            raw=body,
        )

    def verify_payment(self, *, amount: Decimal, currency: str, authority: str) -> GatewayResult:
        gateway_amount = self.amount_to_gateway_units(amount, currency)
        payload = {
            "merchant_id": self.merchant_id,
            "amount": gateway_amount,
            "authority": authority,
        }
        status, body, error, uncertain = self._post("verify.json", payload)
        if error:
            return GatewayResult(ok=False, http_status=status, error=error, raw=body, uncertain=uncertain)
        data = body.get("data") if body else None
        code = data.get("code") if isinstance(data, dict) else None
        if code in {100, 101}:
            ref_id = data.get("ref_id")
            return GatewayResult(
                ok=bool(ref_id),
                code=code,
                transaction_id=str(ref_id) if ref_id is not None else None,
                already_verified=(code == 101),
                http_status=status,
                raw=body,
                error="Verification response did not contain a reference ID." if not ref_id else "",
                uncertain=not bool(ref_id),
            )
        error_code, message = self._error_from_body(body)
        return GatewayResult(ok=False, code=error_code or code, http_status=status, error=message, raw=body)
