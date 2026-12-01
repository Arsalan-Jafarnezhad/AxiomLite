"""Customer-owned addresses saved for faster checkout."""
from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _


class SavedAddress(models.Model):
    """A reusable delivery address owned by exactly one customer."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_addresses",
    )
    label = models.CharField(max_length=60, help_text=_("For example: Home or Office."))
    recipient_name = models.CharField(max_length=120)
    phone_number = models.CharField(max_length=30)
    city = models.CharField(max_length=100)
    province = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=30, blank=True)
    address = models.TextField(max_length=2000)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-is_default", "-modified_at", "label")
        constraints = [
            models.UniqueConstraint(
                fields=("user",),
                condition=Q(is_default=True),
                name="catalog_one_default_saved_address",
            ),
        ]
        verbose_name = _("Saved address")
        verbose_name_plural = _("Saved addresses")

    def __str__(self) -> str:
        return f"{self.label} — {self.city}"

    @property
    def formatted_address(self) -> str:
        """Return the address snapshot stored on an order at checkout."""
        parts = [
            self.recipient_name,
            self.phone_number,
            self.address,
            ", ".join(part for part in (self.city, self.province) if part),
        ]
        if self.postal_code:
            parts.append(f"Postal code: {self.postal_code}")
        return "\n".join(part for part in parts if part)

