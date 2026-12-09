"""
catalog/models/payment.py

Payment model — tracks an individual payment attempt for an Order.

Payment attempts
────────────────
Each row represents one immutable payment attempt. An Order may have multiple
attempts, allowing safe retries without overwriting previous gateway data.

Third-party deps used
─────────────────────
- django-money        MoneyField for ``amount``
- django-model-utils  TimeStampedModel, SoftDeletableModel
- django-lifecycle    @hook decorators
"""

from __future__ import annotations

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.urls import reverse

from model_utils.models import SoftDeletableModel, TimeStampedModel
from django_lifecycle import LifecycleModel, hook, BEFORE_CREATE

from djmoney.models.fields import MoneyField
from djmoney.money import Money

from catalog.constants import DATETIME_DISPLAY_FORMAT
from catalog.utils.formatting import format_money
from catalog.utils.fields import CompactKeyField
from catalog.utils.public_ids import generate_compact_key
from catalog.utils.payment_gateway import PaymentRoute, resolve_payment_route


class Payment(LifecycleModel, SoftDeletableModel, TimeStampedModel):
    """
    Records one independent payment attempt for an Order.

    An order can have multiple attempts, preserving failed/cancelled attempts
    without overwriting their gateway references or audit information.
    """

    class Status(models.IntegerChoices):
        PENDING    = 0, _("Pending")
        SUCCESS    = 1, _("Success")
        FAILED     = 2, _("Failed")
        REFUNDED   = 3, _("Refunded")
        CANCELLED  = 4, _("Cancelled")
        INITIATING = 5, _("Initiating")
        UNKNOWN    = 6, _("Outcome Unknown")
        EXPIRED    = 7, _("Expired")

    class PaymentMethod(models.TextChoices):
        ZARINPAL         = "ZARINPAL",         _("ZarinPal")
        INTERNAL         = "INTERNAL",         _("Internal Gateway")
        BANK_TRANSFER    = "BANK_TRANSFER",    _("Bank Transfer")
        CASH_ON_DELIVERY = "CASH_ON_DELIVERY", _("Cash on Delivery")

    # ── Relations ─────────────────────────────────────────────────────────────
    order = models.ForeignKey(
        "catalog.Order",
        on_delete=models.PROTECT,
        related_name="payments",
    )

    # ── Core ─────────────────────────────────────────────────────────────────
    description = models.TextField(
        max_length=1024,
        default=_("Purchase from our website"),
    )
    status = models.SmallIntegerField(
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    # MoneyField → two DB columns: amount + amount_currency
    amount = MoneyField(
        max_digits=14,
        decimal_places=2,
        default_currency="IRR",
        help_text=_("Total amount charged."),
    )
    value_added_tax = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text=_("VAT percentage (e.g. 10 for 10%)."),
    )
    payment_method = models.CharField(
        max_length=50,
        choices=PaymentMethod.choices,
        blank=True,
        null=True,
    )

    # ── Identifiers ───────────────────────────────────────────────────────────
    payment_id = CompactKeyField(
        max_length=32,
        unique=True,
        default=generate_compact_key,
        editable=False,
    )
    transaction_id = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        help_text=_("Gateway-assigned transaction ID."),
    )
    authority = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        unique=True,
        db_index=True,
        help_text=_("Zarinpal authority token."),
    )
    session_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text=_("ZarinPal transaction session ID required by its refund API."),
    )

    attempt_number = models.PositiveSmallIntegerField(default=1)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    failure_reason = models.TextField(blank=True)
    gateway_error_code = models.CharField(max_length=50, blank=True)
    gateway_error_message = models.TextField(blank=True)
    verification_attempted_at = models.DateTimeField(null=True, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    # ── Network context ───────────────────────────────────────────────────────
    user_ip_address = models.GenericIPAddressField(
        unpack_ipv4=True,
        blank=True,
        null=True,
        db_index=True,
    )
    gateway_response = models.TextField(
        blank=True,
        help_text=_("Raw JSON response from the payment gateway."),
    )

    # ── Timestamps ────────────────────────────────────────────────────────────
    payment_request_time = models.DateTimeField(null=True, blank=True)
    paid_at              = models.DateTimeField(null=True, blank=True)
    refunded_at          = models.DateTimeField(null=True, blank=True)
    cancelled_at         = models.DateTimeField(null=True, blank=True)
    failed_at            = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"Payment {self.payment_id} — {self.get_status_display()}"

    class Meta:
        verbose_name = _("Payment")
        verbose_name_plural = _("Payments")
        ordering = ["-created"]
        constraints = [
            models.UniqueConstraint(
                fields=("order", "attempt_number"),
                name="catalog_unique_payment_attempt_number",
            ),
        ]
        indexes = [models.Index(fields=("status", "expires_at"), name="catalog_pay_st_exp_idx")]

    # ── Lifecycle hooks ───────────────────────────────────────────────────────

    @hook(BEFORE_CREATE)
    def _inherit_order_currency(self) -> None:
        """
        Copies the order's currency onto the payment's ``amount`` field
        when the Payment is first created, ensuring no currency mismatch.
        """
        if self.order_id and self.amount:
            currency = self.order.currency
            self.amount = Money(self.amount.amount, currency)

    # ── Payment routing ───────────────────────────────────────────────────────

    def get_payment_route(self) -> PaymentRoute:
        """
        Returns a :class:`~catalog.payment_gateway.PaymentRoute` describing
        where the user should be directed to complete payment.

        New checkout code should use ``PaymentService`` directly. This helper
        remains for integrations that need to inspect the selected gateway.
        """
        currency = str(self.amount.currency)
        return resolve_payment_route(currency, self.payment_id)

    # ── Display helpers ───────────────────────────────────────────────────────

    @property
    def amount_display(self) -> str:
        return format_money(self.amount)

    @property
    def vat_amount(self) -> Money:
        # ``amount`` is the gross amount charged (base + tax), matching the
        # exact value submitted to the gateway. Extract the inclusive VAT.
        rate = self.value_added_tax
        denominator = Decimal("100") + rate
        vat = Decimal("0") if denominator <= 0 else (
            self.amount.amount * rate / denominator
        ).quantize(Decimal("0.01"))
        return Money(vat, self.amount.currency)

    @property
    def vat_amount_display(self) -> str:
        return format_money(self.vat_amount)

    @property
    def status_class(self) -> str:
        return {
            self.Status.PENDING: "warning",
            self.Status.SUCCESS: "success",
            self.Status.FAILED: "error",
            self.Status.REFUNDED: "warning",
            self.Status.CANCELLED: "error",
            self.Status.INITIATING: "info",
            self.Status.UNKNOWN: "warning",
            self.Status.EXPIRED: "neutral",
        }.get(self.status, "warning")

    @property
    def status_date(self):
        """Most relevant timestamp for the current status."""
        return {
            self.Status.PENDING:   self.created,
            self.Status.SUCCESS:   self.paid_at,
            self.Status.FAILED:    self.failed_at,
            self.Status.REFUNDED:  self.refunded_at,
            self.Status.CANCELLED: self.cancelled_at,
            self.Status.EXPIRED: self.expires_at,
            self.Status.INITIATING: self.payment_request_time,
            self.Status.UNKNOWN: self.verification_attempted_at or self.payment_request_time,
        }.get(self.status)

    @property
    def status_date_display(self) -> str:
        dt = self.status_date
        return dt.strftime(DATETIME_DISPLAY_FORMAT) if dt else "—"

    @property
    def absolute_url(self) -> str:
        return reverse("catalog:payment-detail-panel", kwargs={"payment_id": self.payment_id})

    @property
    def is_iranian_currency(self) -> bool:
        """Convenience flag — ``True`` when this payment will go to Zarinpal."""
        return str(self.amount.currency) in {"IRR", "IRT"}
