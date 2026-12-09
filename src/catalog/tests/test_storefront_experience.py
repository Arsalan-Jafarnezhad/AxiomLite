"""Tests for customer addresses, payment history, and checkout selection."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from djmoney.money import Money

from catalog.checkout_forms import CheckoutForm
from catalog.models import Order, Payment, SavedAddress


class StorefrontExperienceTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            username="experience-owner",
            email="owner@example.test",
            password="test-password",
        )
        self.other_user = user_model.objects.create_user(
            username="experience-other",
            email="other@example.test",
            password="test-password",
        )
        self.order = Order.objects.create(
            user=self.owner,
            currency="IRT",
            subtotal_amount=Money(250_000, "IRT"),
            coupon_discount_amount=Money(0, "IRT"),
            final_amount=Money(250_000, "IRT"),
            shipping_address="Owner delivery address",
            billing_address="Owner delivery address",
        )
        self.address = SavedAddress.objects.create(
            user=self.owner,
            label="Home",
            recipient_name="Test Customer",
            phone_number="09120000000",
            city="Urmia",
            province="West Azerbaijan",
            postal_code="1234567890",
            address="Main street, building 10",
            is_default=True,
        )

    def test_checkout_can_use_an_owned_saved_address(self):
        form = CheckoutForm(
            data={
                "checkout_token": "checkout-token-123",
                "saved_address": str(self.address.pk),
                "shipping_address": "",
                "billing_address": "",
                "coupon_code": "",
            },
            user=self.owner,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIn("Main street, building 10", form.cleaned_data["shipping_address"])

    def test_checkout_rejects_another_customers_saved_address(self):
        foreign_address = SavedAddress.objects.create(
            user=self.other_user,
            label="Private",
            recipient_name="Other Customer",
            phone_number="09121111111",
            city="Tabriz",
            address="Private street",
        )
        form = CheckoutForm(
            data={
                "checkout_token": "checkout-token-456",
                "saved_address": str(foreign_address.pk),
                "shipping_address": "",
                "billing_address": "",
                "coupon_code": "",
            },
            user=self.owner,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("saved_address", form.errors)

    def test_address_book_is_scoped_to_the_signed_in_user(self):
        SavedAddress.objects.create(
            user=self.other_user,
            label="Other private address",
            recipient_name="Other Customer",
            phone_number="09121111111",
            city="Tabriz",
            address="Private street",
        )
        self.client.force_login(
            self.owner,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        response = self.client.get(reverse("catalog:customer-address-list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Home")
        self.assertNotContains(response, "Other private address")

    def test_successful_payment_receipt_is_owner_scoped(self):
        payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.SUCCESS,
            amount=Money(250_000, "IRT"),
            transaction_id="experience-transaction-1",
            attempt_number=1,
        )
        url = reverse(
            "catalog:customer-payment-receipt",
            kwargs={"payment_id": payment.payment_id},
        )
        self.client.force_login(
            self.owner,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(
            self.other_user,
            backend="django.contrib.auth.backends.ModelBackend",
        )
        self.assertEqual(self.client.get(url).status_code, 404)

