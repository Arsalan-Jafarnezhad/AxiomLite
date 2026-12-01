"""Integration tests for fulfilment events, invoices, and refund safeguards."""
from decimal import Decimal
import hashlib
import hmac
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from djmoney.money import Money

from catalog.models import Invoice, Order, Payment, Refund, Shipment
from catalog.services.fulfilment import ShippingService
from catalog.services.invoices import InvoiceService
from catalog.services.refunds import RefundError, RefundService


class FulfilmentOperationsTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="operations-customer", email="ops@example.test", password="test-password"
        )
        self.order = Order.objects.create(
            user=self.user,
            status=Order.Status.PAID,
            currency="IRT",
            subtotal_amount=Money(250_000, "IRT"),
            coupon_discount_amount=Money(0, "IRT"),
            final_amount=Money(250_000, "IRT"),
            shipping_address="Customer address",
            billing_address="Billing address",
        )

    def test_invoice_issuance_is_idempotent_and_snapshots_order(self):
        first, created = InvoiceService.issue(order_id=self.order.order_id)
        second, created_again = InvoiceService.issue(order_id=self.order.order_id)
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Invoice.objects.filter(order=self.order).count(), 1)
        self.assertEqual(first.total_amount.amount, Decimal("250000"))

    def test_invoice_refuses_unpaid_order(self):
        self.order.status = Order.Status.PENDING_PAYMENT
        self.order.save(update_fields=["status", "modified"])
        from catalog.services.invoices import InvoiceError
        with self.assertRaises(InvoiceError):
            InvoiceService.issue(order_id=self.order.order_id)

    def test_shipment_events_are_idempotent_and_advance_order(self):
        shipment = ShippingService.create_shipment(
            order_id=self.order.order_id,
            carrier="Example Carrier",
            tracking_number="TRACK-0001",
        )
        _event, created = ShippingService.record_event(
            tracking_number=shipment.tracking_number,
            status=Shipment.Status.PICKED_UP,
            provider_event_id="event-1",
        )
        duplicate, created_again = ShippingService.record_event(
            tracking_number=shipment.tracking_number,
            status=Shipment.Status.PICKED_UP,
            provider_event_id="event-1",
        )
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(duplicate.pk, _event.pk)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.SHIPPED)
        ShippingService.record_event(
            tracking_number=shipment.tracking_number,
            status=Shipment.Status.DELIVERED,
            provider_event_id="event-2",
        )
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, Order.Status.DELIVERED)

    def test_stale_tracking_event_does_not_regress_current_status(self):
        shipment = ShippingService.create_shipment(
            order_id=self.order.order_id, carrier="Carrier", tracking_number="TRACK-OLD"
        )
        from django.utils import timezone
        from datetime import timedelta
        newer = timezone.now()
        ShippingService.record_event(
            tracking_number=shipment.tracking_number,
            status=Shipment.Status.IN_TRANSIT,
            provider_event_id="newer",
            occurred_at=newer,
        )
        ShippingService.record_event(
            tracking_number=shipment.tracking_number,
            status=Shipment.Status.PICKED_UP,
            provider_event_id="older",
            occurred_at=newer - timedelta(days=1),
        )
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, Shipment.Status.IN_TRANSIT)
        self.assertEqual(shipment.events.count(), 2)

    def test_refund_requires_provider_session_id(self):
        payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.SUCCESS,
            amount=Money(250_000, "IRT"),
            payment_method=Payment.PaymentMethod.ZARINPAL,
            transaction_id="tx-session-required",
            attempt_number=1,
        )
        with self.assertRaises(RefundError):
            RefundService.request(
                payment_id=payment.payment_id,
                amount=Decimal("50000"),
                reason="Customer request",
                requested_by=self.user,
            )
        self.assertEqual(Refund.objects.count(), 0)

    @override_settings(
        ZARINPAL_ACCESS_TOKEN="test-token",
        ZARINPAL_GRAPHQL_URL="https://next.zarinpal.com/api/v4/graphql/",
    )
    @patch.object(RefundService, "_graphql")
    def test_refund_create_then_reconcile_updates_payment_and_order(self, graphql):
        payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.SUCCESS,
            amount=Money(250_000, "IRT"),
            payment_method=Payment.PaymentMethod.ZARINPAL,
            session_id="provider-session-123",
            transaction_id="provider-transaction-123",
            attempt_number=1,
        )
        graphql.return_value = {"resource": {"id": "refund-provider-1", "amount": 250000}}
        refund = RefundService.request(
            payment_id=payment.payment_id,
            amount=Decimal("250000"),
            reason="Customer request",
            requested_by=self.user,
        )
        self.assertEqual(refund.status, Refund.Status.PROCESSING)
        self.assertEqual(refund.provider_reference, "refund-provider-1")
        graphql.return_value = {"refund": {"id": "refund-provider-1", "status": "SUCCESS"}}
        refund = RefundService.reconcile(refund.pk)
        payment.refresh_from_db()
        self.order.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.SUCCEEDED)
        self.assertEqual(payment.status, Payment.Status.REFUNDED)
        self.assertEqual(self.order.status, Order.Status.REFUNDED)
        self.assertEqual(self.order.refund_status, Order.RefundStatus.REFUNDED)

    @override_settings(
        ZARINPAL_ACCESS_TOKEN="test-token",
        ZARINPAL_GRAPHQL_URL="https://next.zarinpal.com/api/v4/graphql/",
    )
    @patch.object(RefundService, "_graphql")
    def test_partial_refund_does_not_replace_order_lifecycle_status(self, graphql):
        payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.SUCCESS,
            amount=Money(250_000, "IRT"),
            payment_method=Payment.PaymentMethod.ZARINPAL,
            session_id="provider-session-partial",
            transaction_id="provider-transaction-partial",
            attempt_number=1,
        )
        graphql.return_value = {"resource": {"id": "refund-provider-partial"}}
        refund = RefundService.request(
            payment_id=payment.payment_id,
            amount=Decimal("50000"),
            reason="Partial return",
            requested_by=self.user,
            idempotency_key="partial-refund-001",
        )
        self.assertEqual(refund.status, Refund.Status.PROCESSING)
        graphql.return_value = {"refund": {"id": "refund-provider-partial", "status": "SUCCESS"}}
        refund = RefundService.reconcile(refund.pk)
        self.order.refresh_from_db()
        payment.refresh_from_db()
        self.assertEqual(refund.status, Refund.Status.SUCCEEDED)
        self.assertEqual(self.order.status, Order.Status.PAID)
        self.assertEqual(self.order.refund_status, Order.RefundStatus.PARTIALLY_REFUNDED)
        self.assertEqual(payment.status, Payment.Status.SUCCESS)

    @override_settings(
        ZARINPAL_ACCESS_TOKEN="test-token",
        ZARINPAL_GRAPHQL_URL="https://next.zarinpal.com/api/v4/graphql/",
    )
    @patch.object(RefundService, "_graphql")
    def test_same_refund_idempotency_key_does_not_submit_twice(self, graphql):
        payment = Payment.objects.create(
            order=self.order,
            status=Payment.Status.SUCCESS,
            amount=Money(250_000, "IRT"),
            payment_method=Payment.PaymentMethod.ZARINPAL,
            session_id="provider-session-idempotent",
            transaction_id="provider-transaction-idempotent",
            attempt_number=1,
        )
        graphql.return_value = {"resource": {"id": "refund-provider-idempotent"}}
        first = RefundService.request(
            payment_id=payment.payment_id,
            amount=Decimal("50000"),
            reason="Duplicate form submission",
            requested_by=self.user,
            idempotency_key="same-refund-key-01",
        )
        second = RefundService.request(
            payment_id=payment.payment_id,
            amount=Decimal("50000"),
            reason="Duplicate form submission",
            requested_by=self.user,
            idempotency_key="same-refund-key-01",
        )
        self.assertEqual(first.pk, second.pk)
        graphql.assert_called_once()

    @override_settings(CATALOG_SHIPPING_WEBHOOK_SECRET="webhook-secret")
    def test_shipping_webhook_rejects_bad_signature(self):
        body = json.dumps({
            "event_id": "evt-1", "tracking_number": "TRACK-X", "status": "IN_TRANSIT",
            "occurred_at": "2026-12-01T10:00:00Z",
        }).encode()
        response = self.client.post(
            reverse("catalog:shipping-webhook"),
            data=body,
            content_type="application/json",
            HTTP_X_AXIOMLITE_SIGNATURE="0" * 64,
        )
        self.assertEqual(response.status_code, 401)

    @override_settings(CATALOG_SHIPPING_WEBHOOK_SECRET="webhook-secret")
    def test_shipping_webhook_accepts_valid_hmac_and_deduplicates_event(self):
        shipment = ShippingService.create_shipment(
            order_id=self.order.order_id, carrier="Carrier", tracking_number="TRACK-SIGNED"
        )
        payload = {
            "event_id": "evt-signed-1", "tracking_number": shipment.tracking_number,
            "carrier": shipment.carrier, "status": "IN_TRANSIT",
            "occurred_at": "2026-12-01T10:00:00Z", "location": "Distribution centre",
        }
        body = json.dumps(payload).encode()
        signature = hmac.new(b"webhook-secret", body, hashlib.sha256).hexdigest()
        first = self.client.post(
            reverse("catalog:shipping-webhook"), data=body, content_type="application/json",
            HTTP_X_AXIOMLITE_SIGNATURE=f"sha256={signature}",
        )
        second = self.client.post(
            reverse("catalog:shipping-webhook"), data=body, content_type="application/json",
            HTTP_X_AXIOMLITE_SIGNATURE=f"sha256={signature}",
        )
        self.assertEqual(first.status_code, 202)
        self.assertFalse(first.json()["duplicate"])
        self.assertEqual(second.status_code, 202)
        self.assertTrue(second.json()["duplicate"])
        self.assertEqual(shipment.events.count(), 1)
