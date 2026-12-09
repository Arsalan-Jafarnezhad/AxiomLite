"""Regression tests for Catalog domain validation and publication rules."""

from django.core.exceptions import ValidationError
from django.test import TestCase
from djmoney.money import Money
from model_bakery import baker

from catalog.models import (
    Brand,
    Category,
    CategoryAttribute,
    Product,
    ProductAttribute,
    ProductAttributeOption,
    ProductAttributeValue,
    ProductVariant,
)
from catalog.services.validation import validate_product_for_publication


class ProductDomainValidationTests(TestCase):
    def setUp(self):
        self.user = baker.make("accounts.User")
        self.category = Category.objects.create(name="Phase 2 Validation Category")
        self.product = Product.objects.create(
            user=self.user,
            category=self.category,
            name="Phase 2 Validation Product",
            description="A product used for domain validation tests.",
            price=Money("250000", "IRT"),
            stock=5,
        )

    def test_attribute_value_must_belong_to_configured_category_schema(self):
        allowed = ProductAttribute.objects.create(name="Allowed Phase 2 Attribute")
        CategoryAttribute.objects.create(
            category=self.category,
            attribute=allowed,
        )
        disallowed = ProductAttribute.objects.create(
            name="Unassigned Phase 2 Attribute"
        )
        value = ProductAttributeValue(
            product=self.product,
            attribute=disallowed,
            value="sample",
        )

        with self.assertRaises(ValidationError):
            value.full_clean()

    def test_publication_requires_required_product_attributes(self):
        attribute = ProductAttribute.objects.create(name="Required Phase 2 Chipset")
        CategoryAttribute.objects.create(
            category=self.category,
            attribute=attribute,
            is_required=True,
        )

        with self.assertRaises(ValidationError):
            validate_product_for_publication(self.product)

        value = ProductAttributeValue(
            product=self.product,
            attribute=attribute,
            value="Example chipset",
        )
        value.full_clean()
        value.save()

        validate_product_for_publication(self.product)

    def test_publication_requires_variant_attribute_on_every_active_variant(self):
        attribute = ProductAttribute.objects.create(
            name="Required Phase 2 Color",
            data_type=ProductAttribute.DataType.CHOICE,
            is_variant=True,
        )
        ProductAttributeOption.objects.create(
            attribute=attribute,
            label="Black",
            value="black",
        )
        CategoryAttribute.objects.create(
            category=self.category,
            attribute=attribute,
            is_required=True,
        )
        variant = ProductVariant.objects.create(
            product=self.product,
            sku="PHASE2-VALIDATION-BLACK",
            name="Black",
            stock=2,
        )

        with self.assertRaises(ValidationError):
            validate_product_for_publication(self.product)

        value = ProductAttributeValue(
            variant=variant,
            attribute=attribute,
            value="black",
        )
        value.full_clean()
        value.save()

        validate_product_for_publication(self.product)

    def test_publication_rejects_inactive_brand(self):
        brand = Brand.objects.create(name="Inactive Phase 2 Brand", is_active=False)
        self.product.brand = brand
        self.product.save(update_fields=("brand", "modified"))

        with self.assertRaises(ValidationError):
            validate_product_for_publication(self.product)

    def test_variant_price_must_match_product_currency(self):
        variant = ProductVariant(
            product=self.product,
            sku="PHASE2-VALIDATION-EUR",
            price=Money("10", "EUR"),
            stock=1,
        )

        with self.assertRaises(ValidationError):
            variant.full_clean()
