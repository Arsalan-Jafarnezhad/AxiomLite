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

    def test_category_cannot_be_its_own_parent(self):
        category = Category.objects.create(name="Self Parent Category")
        category.parent = category

        with self.assertRaises(ValidationError):
            category.save()

    def test_category_cannot_become_child_of_its_descendant(self):
        parent = Category.objects.create(name="Cycle Parent")
        child = Category.objects.create(name="Cycle Child", parent=parent)
        parent.parent = child

        with self.assertRaises(ValidationError):
            parent.save()

        parent.refresh_from_db()
        self.assertIsNone(parent.parent_id)

    def test_existing_category_cycle_is_rejected_and_full_path_does_not_loop(self):
        first = Category.objects.create(name="Existing Cycle First")
        second = Category.objects.create(name="Existing Cycle Second", parent=first)
        Category.objects.filter(pk=first.pk).update(parent=second)
        first.refresh_from_db()

        with self.assertRaises(ValidationError):
            Category(name="Cycle Descendant", parent=first).save()

        self.assertLessEqual(len(first.full_path), 100)

    def test_category_name_is_trimmed_and_blank_name_is_rejected(self):
        category = Category.objects.create(name="  Trimmed Category  ")
        self.assertEqual(category.name, "Trimmed Category")

        with self.assertRaises(ValidationError):
            Category(name="   ").save()

    def test_brand_name_is_trimmed_and_blank_name_is_rejected(self):
        brand = Brand.objects.create(name="  Normalized Brand  ")
        self.assertEqual(brand.name, "Normalized Brand")

        with self.assertRaises(ValidationError):
            Brand(name="   ").save()

    def test_inactive_attribute_cannot_be_assigned_to_a_category(self):
        attribute = ProductAttribute.objects.create(
            name="Inactive Category Attribute", is_active=False
        )
        relation = CategoryAttribute(category=self.category, attribute=attribute)

        with self.assertRaises(ValidationError):
            relation.save()

    def test_attribute_options_validate_choice_type_and_normalize_values(self):
        attribute = ProductAttribute.objects.create(
            name="Choice Attribute", data_type=ProductAttribute.DataType.CHOICE
        )
        option = ProductAttributeOption(
            attribute=attribute, label="  Black  ", value="  black  "
        )
        option.save()
        self.assertEqual(option.label, "Black")
        self.assertEqual(option.value, "black")

        text_attribute = ProductAttribute.objects.create(name="Text Attribute")
        with self.assertRaises(ValidationError):
            ProductAttributeOption(
                attribute=text_attribute, label="Text", value="text"
            ).full_clean()

        with self.assertRaises(ValidationError):
            ProductAttributeOption(
                attribute=attribute, label="   ", value="   "
            ).save()

    def test_attribute_type_cannot_invalidate_existing_options(self):
        attribute = ProductAttribute.objects.create(
            name="Stable Choice Attribute", data_type=ProductAttribute.DataType.CHOICE
        )
        ProductAttributeOption.objects.create(
            attribute=attribute, label="Blue", value="blue"
        )
        attribute.data_type = ProductAttribute.DataType.TEXT

        with self.assertRaises(ValidationError):
            attribute.save()

    def test_attribute_data_type_cannot_change_while_values_exist(self):
        attribute = ProductAttribute.objects.create(
            name="Stable Numeric Attribute",
            data_type=ProductAttribute.DataType.NUMBER,
        )
        ProductAttributeValue.objects.create(
            product=self.product, attribute=attribute, value="16"
        )
        attribute.data_type = ProductAttribute.DataType.BOOLEAN

        with self.assertRaises(ValidationError):
            attribute.save()

    def test_variant_attribute_cannot_be_demoted_while_values_exist(self):
        attribute = ProductAttribute.objects.create(
            name="Stable Variant Attribute",
            data_type=ProductAttribute.DataType.CHOICE,
            is_variant=True,
        )
        ProductAttributeOption.objects.create(
            attribute=attribute, label="Black", value="black"
        )
        variant = ProductVariant.objects.create(
            product=self.product, sku="STABLE-VARIANT-BLACK", stock=1
        )
        ProductAttributeValue.objects.create(
            variant=variant, attribute=attribute, value="black"
        )
        attribute.is_variant = False

        with self.assertRaises(ValidationError):
            attribute.save()

    def test_variant_sku_is_trimmed_and_required(self):
        variant = ProductVariant.objects.create(
            product=self.product, sku="  TRIMMED-SKU  ", stock=1
        )
        self.assertEqual(variant.sku, "TRIMMED-SKU")

        with self.assertRaises(ValidationError):
            ProductVariant(product=self.product, sku="   ").save()

    def test_attribute_value_rejects_inactive_attributes_and_blank_values(self):
        inactive = ProductAttribute.objects.create(
            name="Inactive Value Attribute", is_active=False
        )
        with self.assertRaises(ValidationError):
            ProductAttributeValue(
                product=self.product, attribute=inactive, value="value"
            ).save()

        active = ProductAttribute.objects.create(name="Blank Value Attribute")
        with self.assertRaises(ValidationError):
            ProductAttributeValue(
                product=self.product, attribute=active, value="   "
            ).save()

    def test_publication_collects_invalid_variant_and_missing_required_values(self):
        required = ProductAttribute.objects.create(
            name="Publication Required Color",
            data_type=ProductAttribute.DataType.CHOICE,
            is_variant=True,
        )
        CategoryAttribute.objects.create(
            category=self.category, attribute=required, is_required=True
        )
        invalid_variant = ProductVariant.objects.create(
            product=self.product,
            sku="PUBLICATION-INVALID-PRICE",
            price=Money("10", "IRT"),
            stock=1,
        )
        ProductVariant.objects.filter(pk=invalid_variant.pk).update(
            price_currency="EUR"
        )
        invalid_variant.refresh_from_db()

        with self.assertRaises(ValidationError) as context:
            validate_product_for_publication(self.product)

        messages = " ".join(context.exception.messages)
        self.assertIn("currency", messages.lower())
        self.assertIn("missing", messages.lower())
        self.assertTrue(invalid_variant.pk)
