"""Shipment, refund, invoice, and internal order-operation records."""
from __future__ import annotations

import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from djmoney.models.fields import MoneyField
from model_utils.models import TimeStampedModel


def generate_refund_key() -> str:
    """Return a unique idempotency key for one refund request."""
    return uuid.uuid4().hex


def generate_invoice_number() -> str:
    """Return a human-readable, collision-resistant invoice identifier."""
    return f"INV-{timezone.now():%Y}-{uuid.uuid4().hex[:10].upper()}"


class Shipment(TimeStampedModel):
    class Status(models.TextChoices):
        LABEL_CREATED = "LABEL_CREATED", _("Label created")
        PICKED_UP = "PICKED_UP", _("Picked up")
        IN_TRANSIT = "IN_TRANSIT", _("In transit")
        OUT_FOR_DELIVERY = "OUT_FOR_DELIVERY", _("Out for delivery")
        DELIVERED = "DELIVERED", _("Delivered")
        EXCEPTION = "EXCEPTION", _("Delivery exception")
        RETURNED = "RETURNED", _("Returned")
        CANCELLED = "CANCELLED", _("Cancelled")

    order = models.ForeignKey(
        "catalog.Order", on_delete=models.PROTECT, related_name="shipments"
    )
    carrier = models.CharField(max_length=80)
    service = models.CharField(max_length=80, blank=True)
    tracking_number = models.CharField(max_length=120)
    tracking_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.LABEL_CREATED,
        db_index=True,
    )
    estimated_delivery_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    last_event_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created",)
        constraints = [
            models.UniqueConstraint(
                fields=("carrier", "tracking_number"),
                name="catalog_ship_carrier_track_uq",
            ),
        ]
        indexes = [models.Index(fields=("order", "status"), name="catalog_ship_ord_st_idx")]

    def __str__(self) -> str:
        return f"{self.carrier} · {self.tracking_number}"


class ShipmentEvent(TimeStampedModel):
    class Source(models.TextChoices):
        MANUAL = "MANUAL", _("Manual")
        WEBHOOK = "WEBHOOK", _("Webhook")
        PROVIDER = "PROVIDER", _("Provider API")

    shipment = models.ForeignKey(
        Shipment, on_delete=models.CASCADE, related_name="events"
    )
    provider_event_id = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=24, choices=Shipment.Status.choices)
    description = models.CharField(max_length=500, blank=True)
    location = models.CharField(max_length=180, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    source = models.CharField(max_length=12, choices=Source.choices, default=Source.MANUAL)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-occurred_at", "-pk")
        constraints = [
            models.UniqueConstraint(
                fields=("shipment", "provider_event_id"),
                condition=~Q(provider_event_id=""),
                name="catalog_ship_evt_id_uq",
            ),
        ]
        indexes = [models.Index(fields=("shipment", "occurred_at"), name="catalog_ship_evt_time_idx")]

    def __str__(self) -> str:
        return f"{self.shipment.tracking_number} · {self.get_status_display()}"


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", _("Requested")
        PROCESSING = "PROCESSING", _("Processing")
        SUCCEEDED = "SUCCEEDED", _("Succeeded")
        FAILED = "FAILED", _("Failed")
        UNKNOWN = "UNKNOWN", _("Outcome unknown")

    order = models.ForeignKey(
        "catalog.Order", on_delete=models.PROTECT, related_name="refunds"
    )
    payment = models.ForeignKey(
        "catalog.Payment", on_delete=models.PROTECT, related_name="refunds"
    )
    amount = MoneyField(
        max_digits=14, decimal_places=2, default_currency="IRR",
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    status = models.CharField(
        max_length=12, choices=Status.choices, default=Status.REQUESTED, db_index=True
    )
    idempotency_key = models.CharField(
        max_length=32, unique=True, default=generate_refund_key, editable=False
    )
    provider_reference = models.CharField(max_length=120, blank=True, db_index=True)
    reason = models.CharField(max_length=500)
    failure_reason = models.TextField(blank=True)
    provider_response = models.JSONField(default=dict, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="catalog_refund_requests",
    )
    requested_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created",)
        indexes = [models.Index(fields=("payment", "status"), name="catalog_ref_pay_st_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0), name="catalog_refund_amount_gt_zero"
            ),
        ]

    def __str__(self) -> str:
        return f"Refund {self.pk} · {self.amount} · {self.get_status_display()}"


class Invoice(TimeStampedModel):
    class Status(models.TextChoices):
        ISSUED = "ISSUED", _("Issued")
        VOID = "VOID", _("Void")

    order = models.OneToOneField(
        "catalog.Order", on_delete=models.PROTECT, related_name="invoice"
    )
    invoice_number = models.CharField(
        max_length=32, unique=True, default=generate_invoice_number, editable=False
    )
    currency = models.CharField(max_length=3, default="IRR")
    subtotal_amount = MoneyField(
        max_digits=14, decimal_places=2, default_currency="IRR", default=Decimal("0")
    )
    discount_amount = MoneyField(
        max_digits=14, decimal_places=2, default_currency="IRR", default=Decimal("0")
    )
    tax_amount = MoneyField(
        max_digits=14, decimal_places=2, default_currency="IRR", default=Decimal("0")
    )
    total_amount = MoneyField(
        max_digits=14, decimal_places=2, default_currency="IRR", default=Decimal("0")
    )
    line_items = models.JSONField(default=list)
    customer_name = models.CharField(max_length=180)
    customer_email = models.EmailField(blank=True)
    billing_address = models.TextField(blank=True)
    shipping_address = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ISSUED)
    issued_at = models.DateTimeField(default=timezone.now)
    voided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-issued_at",)

    def __str__(self) -> str:
        return self.invoice_number


class OrderNote(TimeStampedModel):
    """Private staff-only operational note; never exposed to customers."""
    order = models.ForeignKey(
        "catalog.Order", on_delete=models.CASCADE, related_name="internal_notes"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="catalog_order_notes",
    )
    body = models.TextField(max_length=3000)

    class Meta:
        ordering = ("-created",)
        indexes = [models.Index(fields=("order", "created"), name="catalog_note_ord_date_idx")]

    def __str__(self) -> str:
        return f"Internal note for {self.order.order_id}"
