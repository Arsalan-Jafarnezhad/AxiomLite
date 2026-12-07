"""
shop/constants.py

Application-wide constants.  Nothing here imports Django at module load
time — helpers that need settings use lazy functions so they are safe to
call after ``django.setup()``.
"""

from __future__ import annotations

# ── Display ───────────────────────────────────────────────────────────────────

DATETIME_DISPLAY_FORMAT = "%A / %Y - %m - %d / %I:%M:%S %p"

# ── Currency routing ──────────────────────────────────────────────────────────

#: Currencies currently supported by the configured ZarinPal adapter.
#: Other currencies are rejected until another gateway is implemented.
ZARINPAL_CURRENCIES: frozenset[str] = frozenset({"IRT", "IRR"})


def is_zarinpal_currency(currency_code: str) -> bool:
    """Returns ``True`` when *currency_code* should be paid via Zarinpal."""
    return currency_code.upper() in ZARINPAL_CURRENCIES


# ── Zarinpal URLs (lazy — reads settings only when called) ────────────────────

def _zarinpal_domain() -> str:
    from django.conf import settings
    from django.core.exceptions import ImproperlyConfigured

    sandbox = getattr(settings, "ZARINPAL_SANDBOX", None)
    if sandbox is None:
        if not getattr(settings, "DEBUG", False):
            raise ImproperlyConfigured(
                "ZARINPAL_SANDBOX must be configured explicitly when DEBUG is False."
            )
        sandbox = True
    if isinstance(sandbox, str):
        normalized = sandbox.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            sandbox = True
        elif normalized in {"0", "false", "no", "off"}:
            sandbox = False
        else:
            raise ImproperlyConfigured("ZARINPAL_SANDBOX must be a valid boolean.")
    return "sandbox" if sandbox else "payment"


def zarinpal_request_url() -> str:
    return f"https://{_zarinpal_domain()}.zarinpal.com/pg/v4/payment/request.json"


def zarinpal_start_pay_url() -> str:
    # ZarinPal's production payment page is served on www.zarinpal.com;
    # sandbox uses the sandbox host.
    if _zarinpal_domain() == "sandbox":
        return "https://sandbox.zarinpal.com/pg/StartPay/"
    return "https://www.zarinpal.com/pg/StartPay/"


def zarinpal_verify_url() -> str:
    return f"https://{_zarinpal_domain()}.zarinpal.com/pg/v4/payment/verify.json"
