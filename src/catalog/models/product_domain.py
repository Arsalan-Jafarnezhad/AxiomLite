"""Product-domain extensions: brands, variants, media, and dynamic attributes."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from slugify import slugify as unicode_slugify
from django.utils.translation import gettext_lazy as _
from djmoney.models.fields import MoneyField
from djmoney.models.validators import MinMoneyValidator
from model_utils.models import TimeStampedModel

from catalog.utils.product_media import get_brand_logo_path, get_product_gallery_image_path
from catalog.utils.public_ids import format_key, generate_compact_key
from .seo import CatalogSEOModel


class CatalogPublicModel(TimeStampedModel):
    """Abstract base for Catalog entities exposed outside the database."""

    public_id = models.CharField(
        max_length=32,
        unique=True,
        default=generate_compact_key,
        editable=False,
    )

    @property
    def public_id_display(self) -> str:
        """Return the public identifier in the human-readable 8x4 format."""
        return format_key(self.public_id)

    class Meta:
        abstract = True


def _unique_slug(model: type[models.Model], value: str, instance_pk: int | None) -> str:
    """Generate a unique, URL-safe slug for a Catalog record."""
    base = unicode_slugify(value, allow_unicode=False) or "item"
    candidate = base
    suffix = 1
    queryset = model.objects.all()
    if instance_pk is not None:
        queryset = queryset.exclude(pk=instance_pk)

    while queryset.filter(slug=candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1

    return candidate


class Brand(CatalogPublicModel, CatalogSEOModel):
    """A manufacturer or brand associated with one or more products."""

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to=get_brand_logo_path, blank=True, null=True)
    website = models.URLField(max_length=500, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "name")
        verbose_name = _("Brand")
        verbose_name_plural = _("Brands")

    def __str__(self) -> str:
        return f"{self.name} · {self.public_id_display}"

    def clean(self) -> None:
        super().clean()
        self.name = (self.name or "").strip()
        if not self.name:
            raise ValidationError({"name": _("A brand name is required.")})
        self.website = (self.website or "").strip()

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = _unique_slug(type(self), self.name, self.pk)
        self.full_clean()
        super().save(*args, **kwargs)


class ProductVariant(CatalogPublicModel):
    """A purchasable product configuration with its own SKU and stock."""

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="variants",
    )
    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(
        max_length=160,
        blank=True,
        help_text=_(
            "Optional label; attribute values can describe the variant instead."
        ),
    )
    price = MoneyField(
        max_digits=16,
        decimal_places=2,
        default_currency=None,
        null=True,
        blank=True,
        validators=[MinMoneyValidator(0)],
        help_text=_("Optional price override. Blank inherits the product price."),
    )
    stock = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "sku")
        indexes = [
            models.Index(
                fields=("product", "is_active"),
                name="cat_var_prod_act_idx",
            ),
        ]
        verbose_name = _("Product variant")
        verbose_name_plural = _("Product variants")

    def __str__(self) -> str:
        label = self.name or self.sku
        return f"{self.product.name} · {label} · {self.public_id_display}"

    @property
    def is_available(self) -> bool:
        return bool(
            self.is_active
            and self.stock > 0
            and self.product.status == self.product.Status.ENABLED
            and not self.product.is_removed
        )

    def clean(self) -> None:
        super().clean()
        self.sku = (self.sku or "").strip()
        self.name = (self.name or "").strip()
        if not self.sku:
            raise ValidationError({"sku": _("A variant SKU is required.")})
        if self.price is not None and self.product_id:
            if self.price.currency != self.product.price.currency:
                raise ValidationError(
                    {"price": _("Variant price must use the product currency.")}
                )

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class ProductImage(TimeStampedModel):
    """An image in a product gallery; the legacy Product.image stays supported."""

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(upload_to=get_product_gallery_image_path)
    alt_text = models.CharField(max_length=255, blank=True)
    caption = models.CharField(max_length=255, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ("sort_order", "pk")
        constraints = [
            models.UniqueConstraint(
                fields=("product",),
                condition=Q(is_primary=True),
                name="cat_one_primary_img_uq",
            ),
        ]
        indexes = [
            models.Index(
                fields=("product", "sort_order"),
                name="catalog_prodimage_product_idx",
            ),
        ]
        verbose_name = _("Product image")
        verbose_name_plural = _("Product images")

    def __str__(self) -> str:
        position = self.sort_order + 1
        return f"Image {position} · {self.product.name}"


class ProductAttribute(CatalogPublicModel):
    """Reusable, typed product attribute that can be assigned to categories."""

    class DataType(models.TextChoices):
        TEXT = "TEXT", _("Text")
        NUMBER = "NUMBER", _("Number")
        BOOLEAN = "BOOLEAN", _("Boolean")
        CHOICE = "CHOICE", _("Choice")

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True, blank=True)
    data_type = models.CharField(
        max_length=12,
        choices=DataType.choices,
        default=DataType.TEXT,
    )
    unit = models.CharField(max_length=32, blank=True)
    is_filterable = models.BooleanField(default=False)
    is_variant = models.BooleanField(
        default=False,
        help_text=_("True when this attribute distinguishes purchasable variants."),
    )
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "name")
        verbose_name = _("Product attribute")
        verbose_name_plural = _("Product attributes")

    def __str__(self) -> str:
        return f"{self.name} · {self.public_id_display}"

    def clean(self) -> None:
        super().clean()
        self.name = (self.name or "").strip()
        self.unit = (self.unit or "").strip()
        if not self.name:
            raise ValidationError({"name": _("An attribute name is required.")})

        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).values(
                "data_type", "is_variant"
            ).first()
            if previous:
                has_values = self.values.exists()
                if previous["data_type"] != self.data_type and has_values:
                    raise ValidationError(
                        {"data_type": _("An attribute's data type cannot change while it has saved values.")}
                    )
                if previous["is_variant"] != self.is_variant and has_values:
                    raise ValidationError(
                        {"is_variant": _("An attribute's ownership level cannot change while it has saved values.")}
                    )
            if self.data_type != self.DataType.CHOICE and self.options.exists():
                raise ValidationError(
                    {"data_type": _("An attribute with configured options must remain a choice attribute.")}
                )

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = _unique_slug(type(self), self.name, self.pk)
        self.full_clean()
        super().save(*args, **kwargs)


class ProductAttributeOption(TimeStampedModel):
    """Allowed values for a CHOICE-type product attribute."""

    attribute = models.ForeignKey(
        ProductAttribute,
        on_delete=models.CASCADE,
        related_name="options",
    )
    label = models.CharField(max_length=120)
    value = models.CharField(max_length=120)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "label")
        constraints = [
            models.UniqueConstraint(
                fields=("attribute", "value"),
                name="cat_attr_option_value_uq",
            ),
        ]
        verbose_name = _("Attribute option")
        verbose_name_plural = _("Attribute options")

    def __str__(self) -> str:
        return f"{self.attribute.name}: {self.label}"

    def clean(self) -> None:
        super().clean()
        self.label = (self.label or "").strip()
        self.value = (self.value or "").strip()
        field_errors = {}
        if not self.label:
            field_errors["label"] = _("An option label is required.")
        if not self.value:
            field_errors["value"] = _("An option value is required.")
        if field_errors:
            raise ValidationError(field_errors)
        if (
            self.attribute_id
            and self.attribute.data_type != ProductAttribute.DataType.CHOICE
        ):
            raise ValidationError(
                {"attribute": _("Options can only be added to choice-type attributes.")}
            )

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class CategoryAttribute(TimeStampedModel):
    """Assign an attribute to a category and define its category-level order."""

    category = models.ForeignKey(
        "catalog.Category",
        on_delete=models.CASCADE,
        related_name="category_attributes",
    )
    attribute = models.ForeignKey(
        ProductAttribute,
        on_delete=models.CASCADE,
        related_name="category_attributes",
    )
    is_required = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("sort_order", "pk")
        constraints = [
            models.UniqueConstraint(
                fields=("category", "attribute"),
                name="cat_category_attribute_uq",
            ),
        ]
        verbose_name = _("Category attribute")
        verbose_name_plural = _("Category attributes")

    def __str__(self) -> str:
        return f"{self.category.name} · {self.attribute.name}"

    def clean(self) -> None:
        super().clean()
        if not self.category_id or not self.attribute_id:
            return
        if not self.attribute.is_active:
            raise ValidationError(
                {"attribute": _("Inactive attributes cannot be assigned to categories.")}
            )
        relations = CategoryAttribute.objects.filter(
            category_id=self.category_id,
            attribute_id=self.attribute_id,
        )
        if self.pk:
            relations = relations.exclude(pk=self.pk)
        if relations.exists():
            raise ValidationError(
                {"attribute": _("This attribute is already assigned to the category.")}
            )

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class ProductAttributeValue(TimeStampedModel):
    """A typed attribute value belonging to a product OR one product variant."""

    product = models.ForeignKey(
        "catalog.Product",
        on_delete=models.CASCADE,
        related_name="attribute_values",
        null=True,
        blank=True,
    )
    variant = models.ForeignKey(
        ProductVariant,
        on_delete=models.CASCADE,
        related_name="attribute_values",
        null=True,
        blank=True,
    )
    attribute = models.ForeignKey(
        ProductAttribute,
        on_delete=models.PROTECT,
        related_name="values",
    )
    value = models.CharField(max_length=500)

    class Meta:
        ordering = ("attribute__sort_order", "attribute__name")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(product__isnull=False, variant__isnull=True)
                    | Q(product__isnull=True, variant__isnull=False)
                ),
                name="cat_attr_value_one_owner",
            ),
            models.UniqueConstraint(
                fields=("product", "attribute"),
                condition=Q(product__isnull=False),
                name="cat_product_attribute_uq",
            ),
            models.UniqueConstraint(
                fields=("variant", "attribute"),
                condition=Q(variant__isnull=False),
                name="cat_variant_attribute_uq",
            ),
        ]
        verbose_name = _("Product attribute value")
        verbose_name_plural = _("Product attribute values")

    def __str__(self) -> str:
        owner = self.product or self.variant
        return f"{owner} · {self.attribute.name}: {self.value}"

    def clean(self) -> None:
        super().clean()
        self.value = (self.value or "").strip()
        if not self.value:
            raise ValidationError({"value": _("An attribute value is required.")})

        if bool(self.product_id) == bool(self.variant_id):
            raise ValidationError(
                _("An attribute value must belong to exactly one product or variant.")
            )

        if self.attribute_id:
            if not self.attribute.is_active:
                raise ValidationError(
                    {"attribute": _("Inactive attributes cannot be assigned to products or variants.")}
                )
            if self.variant_id and not self.attribute.is_variant:
                raise ValidationError(
                    {"attribute": _("This attribute is not configured for variants.")}
                )
            if self.product_id and self.attribute.is_variant:
                raise ValidationError(
                    {
                        "attribute": _(
                            "Variant attributes must be assigned to a variant."
                        )
                    }
                )

            # When a category has an explicit attribute schema, values may
            # only use attributes assigned to that category. Categories with
            # no configured schema remain compatible with legacy products.
            owner_product = (
                self.product
                if self.product_id
                else self.variant.product if self.variant_id else None
            )
            if owner_product and owner_product.category_id:
                category_schema = CategoryAttribute.objects.filter(
                    category_id=owner_product.category_id
                )
                if (
                    category_schema.exists()
                    and not category_schema.filter(
                        attribute_id=self.attribute_id
                    ).exists()
                ):
                    raise ValidationError(
                        {
                            "attribute": _(
                                "This attribute is not assigned to the product category."
                            )
                        }
                    )

            if self.attribute.data_type == ProductAttribute.DataType.NUMBER:
                try:
                    number = Decimal(self.value)
                    if not number.is_finite():
                        raise InvalidOperation
                except (InvalidOperation, TypeError):
                    raise ValidationError(
                        {"value": _("Enter a valid number for this attribute.")}
                    )
            elif self.attribute.data_type == ProductAttribute.DataType.BOOLEAN:
                if self.value.strip().lower() not in {"true", "false", "1", "0"}:
                    raise ValidationError(
                        {"value": _("Enter true or false for this attribute.")}
                    )
            elif self.attribute.data_type == ProductAttribute.DataType.CHOICE:
                if not self.attribute.options.filter(value=self.value).exists():
                    raise ValidationError(
                        {"value": _("Choose one of the configured attribute options.")}
                    )

    def save(self, *args, **kwargs) -> None:
        self.full_clean()
        super().save(*args, **kwargs)
