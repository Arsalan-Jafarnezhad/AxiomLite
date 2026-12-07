"""Customer-facing cart and checkout forms."""
from django import forms

from catalog.models import SavedAddress

class CheckoutForm(forms.Form):
    checkout_token = forms.CharField(max_length=64, widget=forms.HiddenInput)
    saved_address = forms.ModelChoiceField(
        queryset=SavedAddress.objects.none(),
        required=False,
        label="Use a saved address",
        empty_label="Enter an address manually",
        widget=forms.Select(attrs={"class": "select select-bordered w-full"}),
    )
    shipping_address = forms.CharField(
        label="Shipping address",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "textarea textarea-bordered w-full"}),
        max_length=2000,
    )
    billing_address = forms.CharField(
        label="Billing address",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "class": "textarea textarea-bordered w-full"}),
        max_length=2000,
        help_text="Leave blank to use your shipping address.",
    )
    coupon_code = forms.CharField(
        label="Discount code",
        required=False,
        max_length=32,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full", "autocomplete": "off"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None:
            addresses = SavedAddress.objects.filter(user=user)
            self.fields["saved_address"].queryset = addresses
            default_address = addresses.filter(is_default=True).first()
            if not self.is_bound and default_address:
                self.initial.setdefault("saved_address", default_address.pk)

    def clean(self):
        cleaned_data = super().clean()
        saved_address = cleaned_data.get("saved_address")
        if saved_address is not None:
            cleaned_data["shipping_address"] = saved_address.formatted_address
        elif not cleaned_data.get("shipping_address", "").strip():
            self.add_error("shipping_address", "Choose a saved address or enter a shipping address.")
        return cleaned_data


class CouponCodeForm(forms.Form):
    coupon_code = forms.CharField(
        label="Discount code",
        max_length=32,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full", "placeholder": "Enter discount code"}),
    )
