"""Forms for staff-side shipment, refund, and order-note operations."""
from django import forms
from django.core.validators import RegexValidator

from catalog.models import OrderNote, Shipment, ShipmentEvent


class ShipmentCreateForm(forms.ModelForm):
    class Meta:
        model = Shipment
        fields = (
            "carrier", "service", "tracking_number", "tracking_url",
            "estimated_delivery_at",
        )
        widgets = {
            "estimated_delivery_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class ShipmentEventForm(forms.ModelForm):
    class Meta:
        model = ShipmentEvent
        fields = ("status", "description", "location", "occurred_at", "provider_event_id")
        widgets = {
            "occurred_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }


class RefundRequestForm(forms.Form):
    idempotency_key = forms.CharField(
        max_length=32,
        validators=[RegexValidator(r"^[A-Za-z0-9_-]{8,32}$", "Invalid refund request key.")],
        widget=forms.HiddenInput,
    )
    amount = forms.DecimalField(max_digits=14, decimal_places=2, min_value=0.01)
    reason = forms.CharField(max_length=500, widget=forms.Textarea(attrs={"rows": 2}))


class OrderNoteForm(forms.ModelForm):
    class Meta:
        model = OrderNote
        fields = ("body",)
        widgets = {"body": forms.Textarea(attrs={"rows": 3, "maxlength": 3000})}
