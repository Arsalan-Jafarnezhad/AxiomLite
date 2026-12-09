"""Transactional conversion of a validated cart into an order and payment."""
from __future__ import annotations

from decimal import Decimal
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from djmoney.money import Money

from catalog.models import OffCode, Order, OrderItem, Payment, Product, StockReservation
from catalog.services.pricing import PricingError, calculate_coupon_discount, calculate_payment_total
from catalog.services.payments.gateways.zarinpal import GatewayAmountError, ZarinPalClient
from catalog.services.notifications import queue_order_notification
from catalog.services.inventory import commit_order_reservations


class CheckoutError(ValueError):
    """Raised when the cart can no longer be checked out."""


class CheckoutService:
    @classmethod
    @transaction.atomic
    def create_order(
        cls,
        *,
        user,
        cart: dict[str, int],
        shipping_address: str,
        billing_address: str = "",
        coupon_code: str = "",
        checkout_token: str,
        client_ip: str | None = None,
    ) -> tuple[Order, Payment | None, bool]:
        if not checkout_token or len(checkout_token) > 64:
            raise CheckoutError("The checkout token is missing or invalid.")

        existing = Order.objects.select_for_update().filter(checkout_token=checkout_token).first()
        if existing is not None:
            if existing.user_id != user.pk:
                raise CheckoutError("This checkout token has already been used.")
            return existing, existing.latest_payment, False

        if not cart:
            raise CheckoutError("Your shopping cart is empty.")

        try:
            product_ids = sorted({int(product_id) for product_id in cart})
        except (TypeError, ValueError) as exc:
            raise CheckoutError("The cart contains an invalid product.") from exc

        products = list(
            Product.objects.select_for_update()
            .filter(pk__in=product_ids)
            .order_by("pk")
        )
        product_map = {str(product.pk): product for product in products}
        if len(product_map) != len(product_ids):
            raise CheckoutError("One or more cart products are no longer available.")

        lines: list[tuple[Product, int, Decimal]] = []
        currencies: set[str] = set()
        subtotal = Decimal("0")
        for product_id, raw_quantity in cart.items():
            try:
                quantity = int(raw_quantity)
            except (TypeError, ValueError) as exc:
                raise CheckoutError("The cart contains an invalid quantity.") from exc
            if quantity < 1 or quantity > 99:
                raise CheckoutError("Product quantities must be between 1 and 99.")
            product = product_map[str(int(product_id))]
            if not product.is_available():
                raise CheckoutError(f"{product.name} is no longer available.")
            if product.stock < quantity:
                raise CheckoutError(f"Only {product.stock} units of {product.name} are available.")
            currency = str(product.final_price.currency)
            currencies.add(currency)
            line_price = product.final_price.amount.quantize(Decimal("0.01"))
            subtotal += line_price * quantity
            lines.append((product, quantity, line_price))

        if len(currencies) != 1:
            raise CheckoutError("A single order cannot contain products in different currencies.")
        currency = currencies.pop()
        if currency not in {"IRR", "IRT"}:
            raise CheckoutError("Online checkout currently supports IRR and IRT products only.")
        subtotal = subtotal.quantize(Decimal("0.01"))

        vat_percent = Decimal(str(getattr(settings, "CATALOG_VAT_PERCENT", "0")))
        coupon = None
        discount = Decimal("0")
        if coupon_code.strip():
            try:
                coupon = OffCode.objects.select_for_update().get(code__iexact=coupon_code.strip())
            except OffCode.DoesNotExist as exc:
                raise CheckoutError("The discount code does not exist.") from exc
            try:
                discount = calculate_coupon_discount(coupon, subtotal, currency, user)
            except PricingError as exc:
                raise CheckoutError(str(exc)) from exc

        final_amount = max(Decimal("0"), subtotal - discount).quantize(Decimal("0.01"))
        try:
            _tax_amount, payable_amount = calculate_payment_total(final_amount, vat_percent)
            if payable_amount > 0:
                ZarinPalClient.amount_to_gateway_units(payable_amount, currency)
        except (PricingError, GatewayAmountError) as exc:
            raise CheckoutError(str(exc)) from exc

        order = Order.objects.create(
            user=user,
            checkout_token=checkout_token,
            status=Order.Status.PENDING_PAYMENT,
            currency=currency,
            subtotal_amount=Money(subtotal, currency),
            coupon_discount_amount=Money(discount, currency),
            final_amount=Money(final_amount, currency),
            shipping_address=shipping_address.strip(),
            billing_address=(billing_address or shipping_address).strip(),
            off_code=coupon,
        )

        reservations_expiry = timezone.now() + timedelta(
            minutes=int(getattr(settings, "CATALOG_RESERVATION_MINUTES", 20))
        )
        order_items = []
        reservations = []
        for product, quantity, line_price in lines:
            order_items.append(OrderItem(
                order=order,
                product=product,
                price_at_order=Money(line_price, currency),
                quantity=quantity,
            ))
            # Stock is deducted at reservation time; release restores it, while
            # successful payment commits the hold without another stock change.
            product.stock -= quantity
            if product.stock == 0 and product.status == Product.Status.ENABLED:
                product.status = Product.Status.SOLD_OUT
            product.save(update_fields=["stock", "status", "modified"])
            reservations.append(StockReservation(
                order=order,
                product=product,
                quantity=quantity,
                expires_at=reservations_expiry,
            ))

        OrderItem.objects.bulk_create(order_items)
        StockReservation.objects.bulk_create(reservations)

        if payable_amount == 0:
            # A fully discounted/free order is settled locally; no zero-value
            # request is sent to the gateway.
            order.mark_as_paid()
            commit_order_reservations(order)
            if coupon:
                OffCode.objects.filter(pk=coupon.pk).update(usages=F("usages") + 1)
            transaction.on_commit(
                lambda order_pk=order.pk: queue_order_notification(order_pk, "payment_success")
            )
            from catalog.services.invoices import issue_paid_invoice_after_commit
            transaction.on_commit(
                lambda order_pk=order.pk: issue_paid_invoice_after_commit(order_pk)
            )
            return order, None, True

        # Payment.amount is the exact gross amount submitted to the gateway.
        payment = Payment.objects.create(
            order=order,
            description=f"Purchase order {order.order_id}",
            status=Payment.Status.INITIATING,
            amount=Money(payable_amount, currency),
            value_added_tax=vat_percent,
            payment_method=Payment.PaymentMethod.ZARINPAL,
            user_ip_address=client_ip,
            attempt_number=1,
            expires_at=reservations_expiry,
        )
        return order, payment, True

    @classmethod
    @transaction.atomic
    def create_retry_attempt(
        cls, *, order_id: str, user, client_ip: str | None = None
    ) -> tuple[Order, Payment]:
        order = Order.objects.select_for_update().get(order_id=order_id, user=user)
        if order.status != Order.Status.PENDING_PAYMENT:
            raise CheckoutError("Only orders awaiting payment can be retried.")
        now = timezone.now()
        active_reservations = StockReservation.objects.filter(
            order=order,
            status=StockReservation.Status.RESERVED,
            expires_at__gt=now,
        ).exists()
        if not active_reservations:
            raise CheckoutError("The checkout reservation has expired. Please create a new order.")

        latest = order.payments.order_by("-attempt_number", "-created").first()
        if latest and latest.status in {Payment.Status.PENDING, Payment.Status.INITIATING, Payment.Status.UNKNOWN}:
            raise CheckoutError("A payment attempt is already active or requires reconciliation.")

        attempt = (order.payments.aggregate(max_attempt=models_max_attempt()).get("max_attempt") or 0) + 1
        # Preserve the VAT policy from the original attempt. A settings change
        # must not silently alter the amount when the customer retries payment.
        vat_percent = (
            latest.value_added_tax if latest is not None
            else Decimal(str(getattr(settings, "CATALOG_VAT_PERCENT", "0")))
        )
        try:
            _tax_amount, payable_amount = calculate_payment_total(order.final_amount.amount, vat_percent)
            ZarinPalClient.amount_to_gateway_units(payable_amount, order.currency)
        except (PricingError, GatewayAmountError) as exc:
            raise CheckoutError(str(exc)) from exc
        payment = Payment.objects.create(
            order=order,
            description=f"Payment retry for order {order.order_id}",
            status=Payment.Status.INITIATING,
            amount=Money(payable_amount, order.currency),
            value_added_tax=vat_percent,
            payment_method=Payment.PaymentMethod.ZARINPAL,
            attempt_number=attempt,
            user_ip_address=client_ip,
            expires_at=reservations_expiry_for_order(order),
        )
        return order, payment


def models_max_attempt():
    from django.db.models import Max
    return Max("attempt_number")


def reservations_expiry_for_order(order):
    from django.db.models import Max
    expiry = order.stock_reservations.filter(
        status=StockReservation.Status.RESERVED
    ).aggregate(value=Max("expires_at"))["value"]
    return expiry or (timezone.now() + timedelta(minutes=20))
