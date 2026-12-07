"""Authenticated checkout and safe payment retry endpoints."""
from decimal import Decimal
from uuid import uuid4

from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect, render
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_POST

from catalog.checkout_forms import CheckoutForm
from catalog.models import OffCode, Order, Payment
from catalog.services.cart import CHECKOUT_SESSION_KEY, CartService
from catalog.services.checkout import CheckoutError, CheckoutService
from catalog.services.payments.service import PaymentService
from catalog.services.pricing import PricingError, calculate_coupon_discount, calculate_payment_total
from catalog.utils.request_utils import get_client_ip


def _checkout_context(request, form, snapshot):
    context = {"form": form, "cart": snapshot}
    if snapshot.get("currency_mismatch") or snapshot.get("subtotal") is None:
        context["coupon_error"] = "Your cart must contain products in one currency."
        return context

    coupon_code = (
        form.cleaned_data.get("coupon_code", "") if form.is_bound and form.is_valid()
        else (form.data.get("coupon_code", "") if form.is_bound else form.initial.get("coupon_code", ""))
    )
    discount = Decimal("0")
    if coupon_code:
        coupon = OffCode.objects.filter(code__iexact=coupon_code.strip()).first()
        if coupon is None:
            context["coupon_error"] = "The discount code does not exist."
        else:
            try:
                discount = calculate_coupon_discount(
                    coupon, snapshot["subtotal"], snapshot["currency"], request.user
                )
                context["coupon"] = coupon
            except PricingError as exc:
                context["coupon_error"] = str(exc)

    final_before_tax = max(Decimal("0"), snapshot["subtotal"] - discount)
    vat_percent = Decimal(str(getattr(settings, "CATALOG_VAT_PERCENT", "0")))
    tax_amount, payable = calculate_payment_total(final_before_tax, vat_percent)
    context.update({
        "coupon_discount": discount,
        "final_before_tax": final_before_tax,
        "vat_percent": vat_percent,
        "tax_amount": tax_amount,
        "estimated_payable": payable,
    })
    return context


class CheckoutView(LoginRequiredMixin, View):
    template_name = "catalog/checkout/index.html"

    def get(self, request):
        snapshot = CartService.snapshot(request)
        if not snapshot["items"]:
            messages.info(request, "Your cart is empty.")
            return redirect("catalog:cart")
        if snapshot.get("currency_mismatch"):
            messages.error(request, "Your cart contains multiple currencies. Resolve this in your cart before checkout.")
            return redirect("catalog:cart")
        token = request.session.get(CHECKOUT_SESSION_KEY)
        if not token:
            token = uuid4().hex
            request.session[CHECKOUT_SESSION_KEY] = token
            request.session.modified = True
        form = CheckoutForm(initial={
            "checkout_token": token,
            "coupon_code": request.session.get("catalog_cart_coupon", ""),
        }, user=request.user)
        return render(request, self.template_name, _checkout_context(request, form, snapshot))

    def post(self, request):
        snapshot = CartService.snapshot(request)
        form = CheckoutForm(request.POST, user=request.user)
        form_is_valid = form.is_valid()

        # Resolve duplicate submissions before checking the session cart: the
        # first successful POST deliberately empties that cart.
        if form_is_valid:
            checkout_token = form.cleaned_data["checkout_token"]
            existing = Order.objects.filter(
                checkout_token=checkout_token,
                user=request.user,
            ).first()
            if existing is not None:
                messages.info(request, "This checkout was already submitted.")
                return redirect("catalog:customer-order-detail", order_id=existing.order_id)

        if not snapshot["items"]:
            messages.error(request, "Your shopping cart is empty.")
            return redirect("catalog:cart")
        if snapshot.get("currency_mismatch"):
            form.add_error(None, "Your cart contains multiple currencies. Resolve this in your cart before checkout.")
            return render(request, self.template_name, _checkout_context(request, form, snapshot), status=400)
        if not form_is_valid:
            return render(request, self.template_name, _checkout_context(request, form, snapshot), status=400)

        checkout_token = form.cleaned_data["checkout_token"]
        session_token = request.session.get(CHECKOUT_SESSION_KEY)
        if not session_token or session_token != checkout_token:
            form.add_error(None, "Your checkout session has expired or your cart changed. Refresh checkout and try again.")
            return render(request, self.template_name, _checkout_context(request, form, snapshot), status=409)
        try:
            order, payment, created = CheckoutService.create_order(
                user=request.user,
                cart=CartService.get(request),
                shipping_address=form.cleaned_data["shipping_address"],
                billing_address=form.cleaned_data.get("billing_address", ""),
                coupon_code=form.cleaned_data.get("coupon_code", ""),
                checkout_token=checkout_token,
                client_ip=get_client_ip(request),
            )
        except IntegrityError:
            # A concurrent duplicate POST may race after both requests check
            # for an existing token. The database unique constraint is final.
            existing = Order.objects.filter(
                checkout_token=checkout_token, user=request.user
            ).first()
            if existing is not None:
                messages.info(request, "This checkout was already submitted.")
                return redirect("catalog:customer-order-detail", order_id=existing.order_id)
            raise
        except CheckoutError as exc:
            form.add_error(None, str(exc))
            return render(request, self.template_name, _checkout_context(request, form, snapshot), status=400)

        # The order now owns these items and their stock holds.
        if not created:
            messages.info(request, "This checkout was already submitted. Review its existing order and payment attempt.")
            return redirect("catalog:customer-order-detail", order_id=order.order_id)
        CartService.clear(request)
        if payment is None:
            messages.success(request, "Your order is fully discounted and has been confirmed. No payment is required.")
            return redirect("catalog:customer-order-detail", order_id=order.order_id)
        result = PaymentService.initiate(payment, request)
        if result.ok and result.redirect_url:
            return redirect(result.redirect_url)
        if result.uncertain:
            messages.warning(request, "The gateway request outcome is unknown. Do not submit another payment until this attempt is reconciled.")
        else:
            messages.error(request, "Payment could not be initiated. Your order is saved; you can safely retry from its detail page.")
        return redirect("catalog:customer-order-detail", order_id=order.order_id)


class PaymentRetryView(LoginRequiredMixin, View):
    @method_decorator(require_POST)
    def post(self, request, order_id):
        # Before issuing another charge, verify the previous terminal-looking
        # attempt whenever it has an authority. The browser's Status=NOK return
        # is not sufficient proof that the gateway did not charge the customer.
        existing_order = Order.objects.filter(order_id=order_id, user=request.user).first()
        if existing_order is None:
            messages.error(request, "Order not found.")
            return redirect("catalog:customer-order-list")
        latest = existing_order.latest_payment
        if (
            latest is not None
            and latest.status in {
                Payment.Status.FAILED,
                Payment.Status.CANCELLED,
                Payment.Status.EXPIRED,
            }
            and latest.authority
        ):
            PaymentService.handle_callback(status="OK", authority=latest.authority)
            existing_order.refresh_from_db()
            latest = existing_order.latest_payment
            if latest and latest.status in {
                Payment.Status.SUCCESS,
                Payment.Status.PENDING,
                Payment.Status.INITIATING,
                Payment.Status.UNKNOWN,
            }:
                messages.warning(
                    request,
                    "The previous payment attempt is still active or requires reconciliation. No new charge was started.",
                )
                return redirect("catalog:customer-order-detail", order_id=existing_order.order_id)
        try:
            order, payment = CheckoutService.create_retry_attempt(
                order_id=order_id,
                user=request.user,
                client_ip=get_client_ip(request),
            )
        except (CheckoutError, Order.DoesNotExist) as exc:
            messages.error(request, str(exc) or "Order not found.")
            return redirect("catalog:customer-order-list")
        result = PaymentService.initiate(payment, request)
        if result.ok and result.redirect_url:
            return redirect(result.redirect_url)
        if result.uncertain:
            messages.warning(request, "The gateway request outcome is unknown. Do not retry until this attempt is reconciled.")
        else:
            messages.error(request, result.error or "Payment could not be initiated.")
        return redirect("catalog:customer-order-detail", order_id=order.order_id)
