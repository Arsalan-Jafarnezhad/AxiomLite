"""Focused, network-free tests for the ZarinPal v4 adapter."""
from decimal import Decimal
from unittest.mock import patch

import httpx
from django.test import SimpleTestCase, override_settings

from catalog.services.payments.gateways.zarinpal import (
    GatewayAmountError,
    GatewayConfigurationError,
    ZarinPalClient,
)


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code
        self.is_error = status_code >= 400

    def json(self):
        return self.payload


@override_settings(
    ZARINPAL_SANDBOX=True,
    ZARINPAL_MERCHANT_ID="sandbox-merchant-id",
    ZARINPAL_TIMEOUT=10,
)
class ZarinPalClientTests(SimpleTestCase):
    def test_integer_amount_is_preserved_for_irr_and_irt(self):
        self.assertEqual(ZarinPalClient.amount_to_gateway_units(Decimal("125000"), "IRR"), 125000)
        self.assertEqual(ZarinPalClient.amount_to_gateway_units(Decimal("12500"), "IRT"), 12500)

    def test_fractional_amount_is_rejected_instead_of_rounded(self):
        with self.assertRaises(GatewayAmountError):
            ZarinPalClient.amount_to_gateway_units(Decimal("12500.50"), "IRT")

    def test_unsupported_currency_is_rejected(self):
        with self.assertRaises(GatewayAmountError):
            ZarinPalClient.amount_to_gateway_units(Decimal("100"), "USD")

    @patch("catalog.services.payments.gateways.zarinpal.httpx.post")
    def test_request_sends_expected_payload_and_returns_authority(self, post):
        post.return_value = FakeResponse({"data": {"code": 100, "authority": "A00000000000000000000000000012345678"}})
        result = ZarinPalClient().request_payment(
            amount=Decimal("250000"),
            currency="IRT",
            description="Order 123",
            callback_url="https://example.test/catalog/payments/zarinpal/callback/",
            metadata={"email": "customer@example.test", "mobile": "09120000000"},
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.code, 100)
        self.assertEqual(result.authority, "A00000000000000000000000000012345678")
        self.assertEqual(result.redirect_url, "https://sandbox.zarinpal.com/pg/StartPay/A00000000000000000000000000012345678")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["amount"], 250000)
        self.assertEqual(payload["currency"], "IRT")
        self.assertEqual(payload["merchant_id"], "sandbox-merchant-id")
        self.assertEqual(payload["metadata"]["email"], "customer@example.test")

    @patch("catalog.services.payments.gateways.zarinpal.httpx.post")
    def test_verification_code_101_is_successful_and_idempotent(self, post):
        post.return_value = FakeResponse({"data": {"code": 101, "ref_id": 987654321}})
        result = ZarinPalClient().verify_payment(
            amount=Decimal("250000"), currency="IRT", authority="A-test"
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.already_verified)
        self.assertEqual(result.transaction_id, "987654321")

    @patch("catalog.services.payments.gateways.zarinpal.httpx.post")
    def test_timeout_is_an_unknown_outcome(self, post):
        post.side_effect = httpx.ReadTimeout("gateway timeout")
        result = ZarinPalClient().request_payment(
            amount=Decimal("100"), currency="IRR", description="Order",
            callback_url="https://example.test/callback/",
        )
        self.assertFalse(result.ok)
        self.assertTrue(result.uncertain)

    @override_settings(ZARINPAL_MERCHANT_ID="")
    def test_missing_merchant_id_fails_configuration(self):
        with self.assertRaises(GatewayConfigurationError):
            ZarinPalClient().request_payment(
                amount=Decimal("100"), currency="IRR", description="Order",
                callback_url="https://example.test/callback/",
            )

    @override_settings(ZARINPAL_SANDBOX=False)
    @patch("catalog.services.payments.gateways.zarinpal.httpx.post")
    def test_production_api_url_and_start_pay_host(self, post):
        post.return_value = FakeResponse({"data": {"code": 100, "authority": "A-production"}})
        result = ZarinPalClient().request_payment(
            amount=Decimal("100"), currency="IRR", description="Order",
            callback_url="https://example.test/callback/",
        )
        self.assertEqual(post.call_args.args[0], "https://payment.zarinpal.com/pg/v4/payment/request.json")
        self.assertEqual(result.redirect_url, "https://www.zarinpal.com/pg/StartPay/A-production")
