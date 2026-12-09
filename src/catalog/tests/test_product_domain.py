"""Tests for the extensible Catalog product domain."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from djmoney.money import Money
from model_bakery import baker

from catalog.models import (
    Brand,
    Category,
    CategoryAttribute,
    Product,
    ProductAttribute,
    ProductAttributeValue,
    ProductVariant,
    Order,
    Payment,
)
from catalog.utils.public_ids import format_key, generate_compact_key, normalize_key


class CatalogIdentifierTests(SimpleTestCase):
    def test_generated_keys_are_compact_lowercase_hex(self):
        key = generate_compact_key()

        self.assertRegex(key, r"^[0-9a-f]{32}$")
        self.assertEqual(len(key), 32)

    def test_display_format_uses_eight_groups_of_four(self):
        key = "01a257b1ec5c72b292e74b7dd349623c"

        self.assertEqual(
            format_key(key),
            "01a2-57b1-ec5c-72b2-92e7-4b7d-d349-623c",
        )
        self.assertEqual(normalize_key(format_key(key)), key)

    def test_non_catalog_external_references_are_not_reformatted(self):
        self.assertEqual(format_key("ZARINPAL-AUTHORITY-123"), "ZARINPAL-AUTHORITY-123")
        self.assertEqual(normalize_key("TXN-12345"), "TXN-12345")


class ProductDomainTests(TestCase):
    def setUp(self):
        self.user = baker.make("accounts.User")
        self.category = Category.objects.create(name="Computer Components")
        self.brand = Brand.objects.create(name="Example Hardware")
        self.product = Product.objects.create(
            user=self.user,
            category=self.category,
            brand=self.brand,
            name="Example Graphics Card",
            description="A product-domain test fixture.",
            price=Money("250000", "IRT"),
            stock=5,
        )

    def test_brand_and_variant_public_ids_are_compact_in_storage(self):
        variant = ProductVariant.objects.create(
            product=self.product,
            sku="EXAMPLE-GPU-8GB",
            name="8 GB",
            price=Money("275000", "IRT"),
            stock=2,
        )

        self.assertRegex(self.brand.public_id, r"^[0-9a-f]{32}$")
        self.assertRegex(variant.public_id, r"^[0-9a-f]{32}$")
        self.assertEqual(len(self.brand.public_id_display), 39)
        self.assertIn(self.brand.public_id_display, str(self.brand))
        self.assertIn(variant.public_id_display, str(variant))

    def test_order_and_payment_references_are_compact_in_storage(self):
        order = Order.objects.create(
            user=self.user,
            currency="IRT",
            shipping_address="Test address",
        )
        payment = Payment.objects.create(
            order=order,
            amount=Money("250000", "IRT"),
            status=Payment.Status.PENDING,
        )

        self.assertRegex(Order.objects.values_list("order_id", flat=True).get(pk=order.pk), r"^[0-9a-f]{32}$")
        self.assertRegex(Payment.objects.values_list("payment_id", flat=True).get(pk=payment.pk), r"^[0-9a-f]{32}$")
        self.assertEqual(order.order_id, format_key(Order.objects.values_list("order_id", flat=True).get(pk=order.pk)))
        self.assertEqual(payment.payment_id, format_key(Payment.objects.values_list("payment_id", flat=True).get(pk=payment.pk)))
        self.assertIn(order.order_id, str(order))
        self.assertIn(payment.payment_id, str(payment))
        self.assertEqual(Order.objects.get(order_id=order.order_id).pk, order.pk)
        self.assertEqual(Payment.objects.get(payment_id=payment.payment_id).pk, payment.pk)

    def test_category_can_declare_reusable_attributes(self):
        attribute = ProductAttribute.objects.create(
            name="Memory capacity",
            data_type=ProductAttribute.DataType.NUMBER,
            unit="GB",
            is_filterable=True,
        )
        CategoryAttribute.objects.create(
            category=self.category,
            attribute=attribute,
            is_required=True,
        )

        self.assertIn(attribute, self.category.attributes.all())

    def test_product_attribute_value_validates_its_owner_and_type(self):
        attribute = ProductAttribute.objects.create(
            name="Memory capacity",
            data_type=ProductAttribute.DataType.NUMBER,
        )
        value = ProductAttributeValue(
            product=self.product,
            attribute=attribute,
            value="8192",
        )

        value.full_clean()
        value.save()
        self.assertEqual(self.product.attribute_values.get().value, "8192")

    def test_variant_attribute_cannot_be_assigned_to_the_parent_product(self):
        attribute = ProductAttribute.objects.create(
            name="Color",
            data_type=ProductAttribute.DataType.CHOICE,
            is_variant=True,
        )
        value = ProductAttributeValue(
            product=self.product,
            attribute=attribute,
            value="black",
        )

        with self.assertRaises(ValidationError):
            value.full_clean()

    def test_product_sku_is_optional_for_existing_products(self):
        self.assertIsNone(self.product.sku)
