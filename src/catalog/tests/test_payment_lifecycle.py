"""Database-backed tests for payment finalization and callback idempotency."""
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from djmoney.money import Money

from catalog.models import Order, Payment
from catalog.services.payments.gateways.zarinpal import GatewayResult
from catalog.services.payments.service import PaymentService


@override_settings(ZARINPAL_SANDBOX=True, ZARINPAL_MERCHANT_ID="sandbox-test-merchant")
class PaymentLifecycleTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="catalog-payment-customer",
            email="customer@example.test",
            password="test-password",
        )
        self.order = Order.objects.create(
            user=self.user,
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
            authority="A-test-payment-authority",
            attempt_number=1,
        )

    @patch("catalog.services.payments.service.queue_order_notification")
    @patch("catalog.services.payments.service.commit_order_reservations")
    @patch("catalog.services.payments.service.ZarinPalClient")
    def test_code_100_marks_payment_and_order_paid(self, client_class, commit_stock, queue_notice):
        client_class.return_value.verify_payment.return_value = GatewayResult(
            ok=True,
            code=100,
            transaction_id="987654321",
        )

        with self.captureOnCommitCallbacks(execute=True):
            result = PaymentService.handle_callback(
                status="OK",
                authority=self.payment.authority,
            )

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertTrue(result["ok"])
        self.assertEqual(self.payment.status, Payment.Status.SUCCESS)
        self.assertEqual(self.payment.transaction_id, "987654321")
        self.assertEqual(self.order.status, Order.Status.PAID)
        commit_stock.assert_called_once()
        queue_notice.assert_called_once_with(self.order.pk, "payment_success")

    @patch("catalog.services.payments.service.queue_order_notification")
    @patch("catalog.services.payments.service.commit_order_reservations")
    @patch("catalog.services.payments.service.ZarinPalClient")
    def test_code_101_is_successful_and_duplicate_callback_has_no_side_effects(
        self, client_class, commit_stock, queue_notice
    ):
        client_class.return_value.verify_payment.return_value = GatewayResult(
            ok=True,
            code=101,
            transaction_id="987654322",
            already_verified=True,
        )

        with self.captureOnCommitCallbacks(execute=True):
            first = PaymentService.handle_callback(status="OK", authority=self.payment.authority)
            second = PaymentService.handle_callback(status="OK", authority=self.payment.authority)

        self.order.refresh_from_db()
        self.assertTrue(first["ok"])
        self.assertTrue(second["ok"])
        self.assertTrue(second.get("already_processed"))
        self.assertEqual(self.order.status, Order.Status.PAID)
        client_class.return_value.verify_payment.assert_called_once()
        commit_stock.assert_called_once()
        queue_notice.assert_called_once()

    @patch("catalog.services.payments.service.ZarinPalClient")
    def test_failed_verification_does_not_mark_order_paid(self, client_class):
        client_class.return_value.verify_payment.return_value = GatewayResult(
            ok=False,
            code=-51,
            error="Transaction not successful.",
        )

        result = PaymentService.handle_callback(status="OK", authority=self.payment.authority)

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertFalse(result["ok"])
        self.assertEqual(self.payment.status, Payment.Status.FAILED)
        self.assertEqual(self.order.status, Order.Status.PENDING_PAYMENT)
