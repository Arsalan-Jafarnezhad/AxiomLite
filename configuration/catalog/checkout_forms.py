"""Customer-facing cart and checkout forms."""
from django import forms


class CheckoutForm(forms.Form):
    checkout_token = forms.CharField(max_length=64, widget=forms.HiddenInput)
    shipping_address = forms.CharField(
        label="Shipping address",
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


class CouponCodeForm(forms.Form):
    coupon_code = forms.CharField(
        label="Discount code",
        max_length=32,
        widget=forms.TextInput(attrs={"class": "input input-bordered w-full", "placeholder": "Enter discount code"}),
    )
