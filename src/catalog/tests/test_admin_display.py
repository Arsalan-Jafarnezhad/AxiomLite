"""Regression tests for catalog admin display methods."""

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from model_bakery import baker

from catalog.admin.discount import OffCodeAdmin
from catalog.admin.product import ProductAdmin
from catalog.models import OffCode, Product


class DiscountAdminDisplayTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = OffCodeAdmin(OffCode, AdminSite())

    def test_unsaved_discount_validity_is_safe(self):
        result = self.model_admin.validity_display(OffCode())
        self.assertIn("Save to evaluate", str(result))

    def test_unsaved_discount_total_is_safe(self):
        self.assertEqual(self.model_admin.total_discount_given_display(OffCode()), "—")

    def test_status_badge_renders(self):
        result = self.model_admin.status_badge(OffCode(is_active=True))
        self.assertIn("Active", str(result))


class ProductAdminDisplayTests(SimpleTestCase):
    def setUp(self):
        self.model_admin = ProductAdmin(Product, AdminSite())

    def test_availability_badge_renders(self):
        product = Product(status=Product.Status.ENABLED, stock=1)
        result = self.model_admin.available_column(product)
        self.assertIn("Available", str(result))


class OffCodeAdminAddPageTests(TestCase):
    def test_add_page_renders_for_staff(self):
        admin_user = baker.make(
            get_user_model(), is_staff=True, is_superuser=True, is_active=True
        )
        self.client.force_login(
            admin_user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        response = self.client.get(reverse("admin:catalog_offcode_add"))
        self.assertEqual(response.status_code, 200)
