"""Domain-level validation for Catalog publication and product data."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from catalog.models import CategoryAttribute, Product


def _collect_model_errors(instance, errors: list[str], label: str) -> None:
    """Run model/field validation without stopping the remaining checks."""
    try:
        instance.full_clean(validate_constraints=False)
    except ValidationError as exc:
        errors.extend(f"{label}: {message}" for message in exc.messages)


def validate_product_for_publication(product: Product) -> None:
    """Validate a saved product and its complete active category schema.

    Draft products may be incomplete while being edited. This function is the
    explicit domain boundary used before publication, and reports all
    detectable issues together instead of stopping at the first invalid row.
    """
    errors: list[str] = []

    if product.pk is None:
        raise ValidationError(
            {"publication": [_("Save the product before validating publication.")]}
        )

    if product.is_removed:
        errors.append(str(_("Removed products cannot be published.")))

    _collect_model_errors(product, errors, str(_("Product")))

    if product.brand_id:
        _collect_model_errors(product.brand, errors, str(_("Brand")))
        if not product.brand.is_active:
            errors.append(str(_("An inactive brand cannot be used by a published product.")))

    if product.category_id:
        _collect_model_errors(product.category, errors, str(_("Category")))

    schema = []
    if product.category_id:
        schema = list(
            CategoryAttribute.objects.filter(category_id=product.category_id)
            .select_related("attribute", "category")
            .order_by("sort_order", "pk")
        )

    required_relations = []
    for relation in schema:
        _collect_model_errors(relation, errors, str(_("Category attribute")))
        _collect_model_errors(relation.attribute, errors, str(_("Attribute")))
        if not relation.attribute.is_active:
            if relation.is_required:
                errors.append(
                    str(
                        _("Required attribute %(attribute)s is inactive.")
                        % {"attribute": relation.attribute.name}
                    )
                )
            continue
        if relation.is_required:
            required_relations.append(relation)

    product_values = {}
    for value in (
        product.attribute_values.select_related("attribute")
        .prefetch_related("attribute__options")
    ):
        _collect_model_errors(value.attribute, errors, str(_("Attribute")))
        _collect_model_errors(value, errors, str(_("Product attribute value")))
        product_values[value.attribute_id] = value

    variants = list(
        product.variants.select_related("product")
        .prefetch_related("attribute_values__attribute__options")
        .order_by("pk")
    )
    active_variants = [variant for variant in variants if variant.is_active]
    variant_values = {}
    for variant in active_variants:
        _collect_model_errors(variant, errors, str(_("Variant")))
        values = {}
        for value in variant.attribute_values.all():
            _collect_model_errors(value.attribute, errors, str(_("Attribute")))
            _collect_model_errors(value, errors, str(_("Variant attribute value")))
            values[value.attribute_id] = value
        variant_values[variant.pk] = values

    for relation in required_relations:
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

