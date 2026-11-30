"""Centralised, Decimal-only checkout pricing and coupon validation."""
from __future__ import annotations

from decimal import Decimal

from catalog.models import OffCode, Order

ACTIVE_ORDER_STATUSES = (
    Order.Status.PENDING_PAYMENT,
    Order.Status.PAID,
    Order.Status.PROCESSING,
    Order.Status.SHIPPED,
    Order.Status.DELIVERED,
)


class PricingError(ValueError):
    """Raised when a coupon or currency cannot be applied."""


def calculate_coupon_discount(
    coupon: OffCode,
    subtotal: Decimal,
    currency: str,
    user,
) -> Decimal:
    """Validate a locked coupon and return its discount for this checkout.

    Pending orders reserve a global/per-user usage slot. Successful orders are
    represented by ``OffCode.usages`` and their historical Order records.
    The coupon row must be locked by the caller for concurrent checkout safety.
    """
    if not coupon.is_valid_for_general_check:
        raise PricingError("This discount code is not currently valid.")

    for money_field in (
        coupon.fixed_discount_amount,
        coupon.max_discount_per_use,
        coupon.total_discount_capacity,
        coupon.minimum_order_amount,
    ):
        if money_field and str(money_field.currency) != currency:
            raise PricingError("This discount code uses a different currency.")

    if coupon.minimum_order_amount and subtotal < coupon.minimum_order_amount.amount:
        raise PricingError("The order does not meet this code's minimum amount.")

    active_orders = Order.objects.filter(off_code=coupon, status__in=ACTIVE_ORDER_STATUSES)
    pending_global = active_orders.filter(status=Order.Status.PENDING_PAYMENT).count()
    paid_global = active_orders.exclude(status=Order.Status.PENDING_PAYMENT).count()
    global_uses = max(coupon.usages, paid_global) + pending_global
    if coupon.usage_limit is not None and global_uses >= coupon.usage_limit:
        raise PricingError("This discount code has reached its usage limit.")

    user_uses = active_orders.filter(user=user).count()
    if coupon.usage_limit_per_user is not None and user_uses >= coupon.usage_limit_per_user:
        raise PricingError("You have reached the usage limit for this discount code.")

    discount = coupon.calculate_discount_amount(subtotal)
    if discount <= 0:
        raise PricingError("This discount code does not apply to this order.")

    if coupon.total_discount_capacity:
        used = coupon.total_discount_given
        remaining = max(Decimal("0"), coupon.total_discount_capacity.amount - used)
        discount = min(discount, remaining)

    discount = min(subtotal, discount).quantize(Decimal("0.01"))
    if discount <= 0:
        raise PricingError("This discount code has no remaining discount budget.")
    return discount


def calculate_payment_total(order_total: Decimal, vat_percent: Decimal) -> tuple[Decimal, Decimal]:
    """Return (tax amount, total payable), quantized to the MoneyField scale."""
    base = Decimal(str(order_total))
    rate = Decimal(str(vat_percent))
    if rate < 0:
        raise PricingError("VAT percentage cannot be negative.")
    tax = (base * rate / Decimal("100")).quantize(Decimal("0.01"))
    return tax, (base + tax).quantize(Decimal("0.01"))
