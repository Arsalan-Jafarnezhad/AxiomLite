"""Regression tests for payment-result privacy and order currency integrity."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from djmoney.money import Money

from catalog.models import Order, OrderItem, Payment


@override_settings(CATALOG_PAYMENT_RESULT_TOKEN_MAX_AGE=900)
class PaymentResultAccessTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="payment-result-owner",
            email="owner@example.test",
            password="test-password",
        )
        self.other_user = user_model.objects.create_user(
            username="payment-result-other",
            email="other@example.test",
            password="test-password",
        )
        self.order = Order.objects.create(
            user=self.owner,
            currency="IRT",
            subtotal_amount=Money(250_000, "IRT"),
            coupon_discount_amount=Money(0, "IRT"),
            final_amount=Money(250_000, "IRT"),
            shipping_address="Test address",
            billing_address="Test address",
        )
        self.payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.PENDING,
            amount=Money(250_000, "IRT"),
            authority="A-result-page-test",
            attempt_number=1,
        )
        self.result_url = reverse(
            "catalog:payment-result",
            kwargs={"payment_id": self.payment.payment_id},
        )

    def test_anonymous_direct_access_is_not_allowed(self):
        response = self.client.get(self.result_url)
        self.assertEqual(response.status_code, 404)

    def test_order_owner_can_view_result_without_token(self):
        self.client.force_login(
            self.owner,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        response = self.client.get(self.result_url)
        self.assertEqual(response.status_code, 200)

    def test_another_authenticated_user_cannot_view_result(self):
        self.client.force_login(
            self.other_user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        response = self.client.get(self.result_url)
        self.assertEqual(response.status_code, 404)

    @patch("catalog.views.payments.PaymentService.handle_callback")
    def test_public_callback_issues_a_working_signed_result_link(self, handle_callback):
        handle_callback.return_value = {"ok": True, "payment": self.payment}

        callback_url = reverse("catalog:zarinpal-callback")
        callback_response = self.client.get(
            callback_url,
            {"Status": "OK", "Authority": self.payment.authority},
        )

        self.assertEqual(callback_response.status_code, 302)
        self.assertIn("token=", callback_response["Location"])

        result_response = self.client.get(callback_response["Location"])
        self.assertEqual(result_response.status_code, 200)

    def test_invalid_result_token_is_not_accepted(self):
        response = self.client.get(self.result_url, {"token": "invalid-token"})
        self.assertEqual(response.status_code, 404)


class OrderCurrencyIntegrityTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="currency-integrity-user",
            email="currency@example.test",
            password="test-password",
        )
        self.order = Order.objects.create(
            user=self.user,
            currency="IRT",
            subtotal_amount=Money(0, "IRT"),
            coupon_discount_amount=Money(0, "IRT"),
            final_amount=Money(0, "IRT"),
            shipping_address="Test address",
            billing_address="Test address",
        )

    def test_recalculation_rejects_items_in_a_different_currency(self):
        OrderItem.objects.create(
            order=self.order,
            product=None,
            price_at_order=Money(100, "USD"),
            quantity=1,
        )

        with self.assertRaisesRegex(ValueError, "USD"):
            self.order.recalculate_amounts()

    def test_recalculation_accepts_items_in_the_order_currency(self):
        OrderItem.objects.create(
            order=self.order,
            product=None,
            price_at_order=Money(100, "IRT"),
            quantity=2,
        )

        self.order.recalculate_amounts()

        self.assertEqual(self.order.subtotal_amount, Money(200, "IRT"))
        self.assertEqual(self.order.final_amount, Money(200, "IRT"))
