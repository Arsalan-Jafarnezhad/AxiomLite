"""
shop/formatting.py

Pure display helpers — no ORM, no models, trivially unit-testable.
"""

from __future__ import annotations

from typing import Any

from moneyed import Money  # transitive dep of django-money
from babel.numbers import get_currency_symbol

CURRENCY_SYMBOLS = {
    "IRT": "T",
    "IRR": "R",
    "USD": "$",
    "EUR": "EUR",
}

def format_money(amount) -> str:
    """Format a Money instance using its currency symbol."""
    if amount is None:
        return ""

    currency_code = amount.currency.code

    symbol = CURRENCY_SYMBOLS.get(currency_code)

    if symbol is None:
        symbol = get_currency_symbol(
            currency_code,
            locale="en_US",
        )

    return f"{symbol}{amount.amount:,.2f}"
def format_price(amount: Any, currency: str = "IRT") -> str:
    """
    Convenience wrapper when you have a raw number rather than a ``Money`` obj.
    """
    if str(currency) in {"IRT", "IRR"}:
        suffix = "T" if currency == "IRT" else "R"
        return f"{amount:,.0f} {suffix}"
    return f"{currency} {amount:,.2f}"


def get_polarity_color_class(polarity: float) -> str:
    """Maps a 0–100 polarity score to a CSS severity token."""
    if polarity >= 80:
        return "success"
    if polarity >= 60:
        return "info"
    if polarity >= 40:
        return "warning"
    return "error"
