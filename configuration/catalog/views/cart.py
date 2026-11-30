"""Session-cart views. State-changing actions are POST-only."""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render, resolve_url
from django.views import View
from django.views.decorators.http import require_POST
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.decorators import method_decorator

from catalog.checkout_forms import CouponCodeForm
from catalog.models import OffCode
from catalog.services.cart import CartError, CartService
from catalog.services.pricing import PricingError, calculate_coupon_discount


class CartView(View):
    template_name = "catalog/cart/view.html"

    def get(self, request):
        try:
            snapshot = CartService.snapshot(request)
        except CartError as exc:
            messages.error(request, str(exc))
            snapshot = {"items": [], "subtotal": 0, "total_units": 0, "distinct_products": 0, "currency": "IRR", "issues": [str(exc)]}
        context = {
            "cart": snapshot,
            "coupon_form": CouponCodeForm(),
            "login_url": resolve_url(settings.LOGIN_URL),
        }
        code = request.session.get("catalog_cart_coupon", "")
        if code and request.user.is_authenticated and not snapshot.get("currency_mismatch"):
            coupon = OffCode.objects.filter(code__iexact=code).first()
            if coupon:
                try:
                    discount = calculate_coupon_discount(
                        coupon, snapshot["subtotal"], snapshot["currency"], request.user
                    )
                    context["coupon"] = coupon
                    context["coupon_discount"] = discount
                    context["cart_total"] = snapshot["subtotal"] - discount
                except PricingError as exc:
                    context["coupon_error"] = str(exc)
            else:
                context["coupon_error"] = "The saved discount code is no longer available."
        if "cart_total" not in context:
            context["cart_total"] = snapshot["subtotal"]
        return render(request, self.template_name, context)

    def post(self, request):
        form = CouponCodeForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Enter a valid discount code.")
            return redirect("catalog:cart")
        if not request.user.is_authenticated:
            messages.info(request, "Sign in before applying a customer-specific discount code.")
            return redirect(resolve_url(settings.LOGIN_URL))
        code = form.cleaned_data["coupon_code"].strip()
        coupon = OffCode.objects.filter(code__iexact=code).first()
        if not coupon:
            messages.error(request, "Discount code not found.")
            return redirect("catalog:cart")
        try:
            snapshot = CartService.snapshot(request)
            if snapshot.get("currency_mismatch"):
                raise PricingError("A discount cannot be applied while the cart contains multiple currencies.")
            calculate_coupon_discount(coupon, snapshot["subtotal"], snapshot["currency"], request.user)
        except (CartError, PricingError) as exc:
            messages.error(request, str(exc))
            return redirect("catalog:cart")
        request.session["catalog_cart_coupon"] = coupon.code
        request.session.modified = True
        messages.success(request, "Discount code saved. It will be revalidated during checkout.")
        return redirect("catalog:cart")


@method_decorator(require_POST, name="dispatch")
class CartAddView(View):
    def post(self, request, product_id):
        try:
            quantity = int(request.POST.get("quantity", 1))
            CartService.add(request, product_id, quantity)
            messages.success(request, "Product added to your cart.")
        except (ValueError, CartError) as exc:
            messages.error(request, str(exc))
        next_url = request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(next_url)
        return redirect("catalog:cart")


@method_decorator(require_POST, name="dispatch")
class CartUpdateView(View):
    def post(self, request, product_id):
        try:
            quantity = int(request.POST.get("quantity", 0))
            CartService.set_quantity(request, product_id, quantity)
            messages.success(request, "Cart quantity updated.")
        except (ValueError, CartError) as exc:
            messages.error(request, str(exc))
        return redirect("catalog:cart")


@method_decorator(require_POST, name="dispatch")
class CartRemoveView(View):
    def post(self, request, product_id):
        CartService.remove(request, product_id)
        messages.success(request, "Product removed from your cart.")
        return redirect("catalog:cart")


@method_decorator(require_POST, name="dispatch")
class CartClearView(View):
    def post(self, request):
        CartService.clear(request)
        messages.success(request, "Your cart is empty now.")
        return redirect("catalog:cart")
