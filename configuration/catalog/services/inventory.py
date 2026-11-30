"""Stock reservation, commitment, and release operations."""
from __future__ import annotations

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from catalog.models import Product, StockReservation


@transaction.atomic
def commit_order_reservations(order) -> None:
    """Commit existing holds after payment; stock was deducted at reservation."""
    reservations = (
        StockReservation.objects.select_for_update()
        .filter(order=order, status=StockReservation.Status.RESERVED)
        .select_related("product")
    )
    for reservation in reservations:
        Product.objects.filter(pk=reservation.product_id).update(
            selling_count=F("selling_count") + reservation.quantity
        )
        reservation.status = StockReservation.Status.COMMITTED
        reservation.committed_at = timezone.now()
        reservation.save(update_fields=["status", "committed_at", "modified"])


@transaction.atomic
def release_order_reservations(order, *, expired: bool = False) -> int:
    """Return uncommitted reserved units to stock exactly once."""
    reservations = list(
        StockReservation.objects.select_for_update()
        .filter(order=order, status=StockReservation.Status.RESERVED)
        .select_related("product")
    )
    released = 0
    for reservation in reservations:
        product = Product.objects.select_for_update().filter(pk=reservation.product_id).first()
        if product is not None:
            product.stock += reservation.quantity
            if product.stock > 0 and product.status == Product.Status.SOLD_OUT and not product.is_removed:
                product.status = Product.Status.ENABLED
            product.save(update_fields=["stock", "status", "modified"])
        reservation.status = (
            StockReservation.Status.EXPIRED if expired else StockReservation.Status.RELEASED
        )
        reservation.released_at = timezone.now()
        reservation.save(update_fields=["status", "released_at", "modified"])
        released += reservation.quantity
    return released
