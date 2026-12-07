"""Forms for the customer address book."""
from django import forms

from catalog.models import SavedAddress


class SavedAddressForm(forms.ModelForm):
    class Meta:
        model = SavedAddress
        fields = (
            "label",
            "recipient_name",
            "phone_number",
            "city",
            "province",
            "postal_code",
            "address",
            "is_default",
        )
        widgets = {
            "address": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                css_class = "checkbox checkbox-primary"
            elif isinstance(widget, forms.Textarea):
                css_class = "textarea textarea-bordered w-full"
            else:
                css_class = "input input-bordered w-full"
            widget.attrs["class"] = (
                f"{widget.attrs.get('class', '')} {css_class}".strip()
            )

