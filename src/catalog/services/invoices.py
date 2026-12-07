"""Idempotent invoice issuance using immutable order/payment snapshots."""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from djmoney.money import Money

from catalog.models import Invoice, Order, Payment


class InvoiceError(ValueError):
    """Raised when an order is not eligible for invoice issuance."""


class InvoiceService:
    @classmethod
    @transaction.atomic
    def issue(cls, *, order_id: str) -> tuple[Invoice, bool]:
        order = Order.objects.select_for_update().select_related("user").get(order_id=order_id)
        if order.status not in {
            Order.Status.PAID,
            Order.Status.PROCESSING,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
            Order.Status.REFUNDED,
        }:
            raise InvoiceError("An invoice can only be issued for a paid order.")

        existing = Invoice.objects.filter(order=order).first()
        if existing:
            return existing, False

        payment = order.payments.filter(
            status__in=(Payment.Status.SUCCESS, Payment.Status.REFUNDED)
        ).order_by("-paid_at", "-created").first()
        gross = payment.amount.amount if payment else order.final_amount.amount
        tax = max(Decimal("0"), gross - order.final_amount.amount)
        items = []
        for item in order.items.select_related("product").all():
            items.append({
                "name": item.product.name if item.product else "Deleted product",
                "sku": getattr(item.product, "sku", "") if item.product else "",
                "quantity": item.quantity,
                "unit_price": str(item.price_at_order.amount),
                "line_total": str(item.subtotal.amount),
                "currency": str(item.price_at_order.currency),
            })

        name = (
            order.user.get_full_name().strip()
            or getattr(order.user, "username", "Customer")
        )
        invoice = Invoice.objects.create(
            order=order,
            currency=order.currency,
            subtotal_amount=Money(order.subtotal_amount.amount, order.currency),
            discount_amount=Money(order.coupon_discount_amount.amount, order.currency),
            tax_amount=Money(tax, order.currency),
            total_amount=Money(gross, order.currency),
            line_items=items,
            customer_name=name[:180],
            customer_email=(order.user.email or "")[:254],
            billing_address=order.billing_address,
            shipping_address=order.shipping_address,
            issued_at=timezone.now(),
        )
        return invoice, True


def issue_paid_invoice_after_commit(order_pk: int) -> None:
    """Best-effort invoice creation after payment has already committed.

    Invoice generation must never roll back a verified payment. A failed
    automatic issuance is logged and remains available through the staff
    order-operations page.
    """
    import logging

    from catalog.models import Order

    logger = logging.getLogger(__name__)
    try:
        order = Order.objects.only("order_id").get(pk=order_pk)
        InvoiceService.issue(order_id=order.order_id)
    except Exception:
        logger.exception("Automatic invoice issuance failed for order_pk=%s", order_pk)
