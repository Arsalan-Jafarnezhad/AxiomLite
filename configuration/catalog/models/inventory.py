"""Inventory reservations held while a customer completes checkout."""
from __future__ import annotations

from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from model_utils.models import TimeStampedModel


class StockReservation(TimeStampedModel):
    class Status(models.TextChoices):
        RESERVED = "RESERVED", _("Reserved")
        COMMITTED = "COMMITTED", _("Committed")
        RELEASED = "RELEASED", _("Released")
        EXPIRED = "EXPIRED", _("Expired")

    order = models.ForeignKey(
        "catalog.Order", on_delete=models.CASCADE, related_name="stock_reservations"
    )
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="stock_reservations"
    )
    quantity = models.PositiveIntegerField()
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.RESERVED, db_index=True
    )
    expires_at = models.DateTimeField(db_index=True)
    committed_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Stock Reservation")
        verbose_name_plural = _("Stock Reservations")
        constraints = [
            models.UniqueConstraint(fields=("order", "product"), name="catalog_unique_order_product_reservation"),
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="catalog_stock_reservation_quantity_gt_zero"),
        ]
        indexes = [models.Index(fields=("status", "expires_at"), name="catalog_stock_st_exp_idx")]

    def __str__(self) -> str:
        return f"{self.quantity} × {self.product} for {self.order.order_id} ({self.status})"

    @property
    def is_active(self) -> bool:
        return self.status == self.Status.RESERVED and self.expires_at > timezone.now()
