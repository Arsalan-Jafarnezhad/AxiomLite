from django import template

from catalog.utils.formatting import (
    format_money as _format_money,
    format_price as _format_price,
    get_polarity_color_class,
)

register = template.Library()


@register.filter
def format_money(amount):
    """Format a Money instance or numeric amount using catalog.utils.format_money."""
    try:
        return _format_money(amount)
    except Exception:
        return str(amount)


@register.filter
def format_price(amount, currency="IRT"):
    """Format a raw number as a price string."""
    try:
        return _format_price(amount, currency)
    except Exception:
        return str(amount)


@register.filter
def polarity_color(polarity):
    """Map a 0–100 polarity score to a CSS severity token."""
    return get_polarity_color_class(polarity)


@register.filter
def model_fields(obj):
    """
    Returns a list of ``{"label": ..., "value": ...}`` dicts for every
    concrete field on *obj*, in declaration order.

    Used by ``generic_detail.html`` so a single template can render the
    detail page for any model without hand-writing a field list per model.
    Display-only helper properties (``*_display``, ``final_price`` etc.)
    are NOT included here — add them explicitly in a model-specific
    template block if you need them front and center.
    """
    rows = []
    for field in obj._meta.get_fields():
        if not getattr(field, "concrete", False):
            continue
        if field.many_to_many or field.name == "checkout_token":
            continue
        try:
            value = getattr(obj, field.name)
        except Exception:
            continue
        # Prefer the human-readable choice label when available.
        display_getter = getattr(obj, f"get_{field.name}_display", None)
        if callable(display_getter):
            value = display_getter()
        rows.append({"label": field.verbose_name, "value": value})
    return rows


@register.filter
def getattribute(obj, name):
    return getattr(obj, name, "")
