"""Domain-level validation for Catalog publication and product data."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from catalog.models import CategoryAttribute, Product


def validate_product_for_publication(product: Product) -> None:
    """Validate product fields and required category attributes before enabling it.

    This is explicit rather than part of ``save()``: products can be created
    and edited incrementally, but the transition to ENABLED must enforce the
    complete category attribute schema.
    """
    errors: list[str] = []

    if product.is_removed:
        errors.append(str(_("Removed products cannot be published.")))

    product.full_clean(validate_unique=False, validate_constraints=False)

    if product.brand_id and not product.brand.is_active:
        errors.append(
            str(_("An inactive brand cannot be used by a published product."))
        )

    product_values = {
        value.attribute_id: value
        for value in product.attribute_values.select_related("attribute").all()
    }
    for value in product_values.values():
        value.full_clean(validate_unique=False, validate_constraints=False)

    variants = product.variants.select_related("product").prefetch_related(
        "attribute_values__attribute"
    )
    active_variants = [variant for variant in variants if variant.is_active]
    variant_values = {}
    for variant in active_variants:
        variant.full_clean(validate_unique=False, validate_constraints=False)
        values = {
            value.attribute_id: value
            for value in variant.attribute_values.all()
        }
        variant_values[variant.pk] = values
        for value in values.values():
            value.full_clean(validate_unique=False, validate_constraints=False)

    if product.category_id:
        required_attributes = (
            CategoryAttribute.objects.filter(
                category_id=product.category_id,
                is_required=True,
                attribute__is_active=True,
            )
            .select_related("attribute")
            .order_by("sort_order", "pk")
        )
    else:
        required_attributes = CategoryAttribute.objects.none()

    for relation in required_attributes:
        attribute = relation.attribute

        if attribute.is_variant:
            if not active_variants:
                errors.append(
                    str(
                        _(
                            "At least one active variant is required for "
                            "the %(attribute)s attribute."
                        )
                        % {"attribute": attribute.name}
                    )
                )
                continue

            for variant in active_variants:
                if attribute.pk not in variant_values[variant.pk]:
                    errors.append(
                        str(
                            _(
                                "Variant %(sku)s is missing the required "
                                "%(attribute)s value."
                            )
                            % {"sku": variant.sku, "attribute": attribute.name}
                        )
                    )
            continue

        if attribute.pk not in product_values:
            errors.append(
                str(
                    _(
                        "The product is missing the required "
                        "%(attribute)s value."
                    )
                    % {"attribute": attribute.name}
                )
            )

    if errors:
        raise ValidationError({"publication": errors})

