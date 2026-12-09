"""Tests for the canonical customer storefront and staff catalog routes."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from djmoney.money import Money
from model_bakery import baker

from catalog.models import Product


class StorefrontRoutingTests(TestCase):
    def setUp(self):
        seller = baker.make(get_user_model())
        self.product = baker.make(
            Product,
            user=seller,
            name="Storefront test product",
            description="A product available for cart tests.",
            price=Money("125000", "IRR"),
            status=Product.Status.ENABLED,
            stock=5,
        )

    def test_products_is_the_customer_storefront(self):
        response = self.client.get(reverse("catalog:storefront"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/storefront/index.html")
        self.assertContains(response, "Storefront test product")
        self.assertContains(response, "Add to cart")

    def test_product_detail_contains_cart_action(self):
        response = self.client.get(
            reverse("catalog:storefront-product-detail", kwargs={"slug": self.product.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Add to cart")

    def test_legacy_store_url_redirects(self):
        response = self.client.get("/catalog/store/?q=keyboard")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/catalog/products/?q=keyboard")

    def test_add_to_cart_endpoint_accepts_listing_submission(self):
        response = self.client.post(
            reverse("catalog:cart-add", kwargs={"product_id": self.product.pk}),
            {"quantity": "1"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.session["cart"], {str(self.product.pk): 1})

    def test_product_management_requires_staff(self):
        response = self.client.get(reverse("catalog:product-list"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_staff_can_open_product_management(self):
        staff_user = baker.make(get_user_model(), is_staff=True, is_active=True)
        self.client.force_login(
            staff_user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        response = self.client.get(reverse("catalog:product-list"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "catalog/generic_list.html")
