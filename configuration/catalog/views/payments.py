"""Public ZarinPal callback and minimal payment-result page."""
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.views.generic import DetailView

from catalog.models import Payment
from catalog.services.payments.service import PaymentService


class ZarinPalCallbackView(View):
    """Public gateway return endpoint; do not require a customer session."""
    http_method_names = ["get", "head", "options"]

    def get(self, request):
        result = PaymentService.handle_callback(
            status=request.GET.get("Status", ""),
            authority=request.GET.get("Authority", ""),
        )
        payment = result.get("payment")
        if payment is None:
            return render(request, "catalog/payment/result.html", {
                "result_state": "invalid",
                "result_message": result.get("message", "Payment reference was not found."),
            }, status=404)
        # The gateway callback is public, so issue a short-lived signed token
        # instead of exposing the payment result to anyone who knows its ID.
        from urllib.parse import urlencode
        from django.core import signing
        from django.urls import reverse

        token = signing.dumps(
            {"payment_id": payment.payment_id},
            salt="catalog.payment-result",
            compress=True,
        )
        result_url = reverse("catalog:payment-result", kwargs={"payment_id": payment.payment_id})
        return redirect(f"{result_url}?{urlencode({'token': token})}")


class PaymentResultView(DetailView):
    model = Payment
    slug_field = "payment_id"
    slug_url_kwarg = "payment_id"
    context_object_name = "payment"
    template_name = "catalog/payment/result.html"

    def get_queryset(self):
        return super().get_queryset().select_related("order", "order__user")

    def get_object(self, queryset=None):
        from django.conf import settings
        from django.core import signing

        payment = super().get_object(queryset)
        user = self.request.user

        if user.is_authenticated and payment.order.user_id == user.pk:
            return payment

        token = self.request.GET.get("token", "")
        try:
            payload = signing.loads(
                token,
                salt="catalog.payment-result",
                max_age=getattr(settings, "CATALOG_PAYMENT_RESULT_TOKEN_MAX_AGE", 900),
            )
        except signing.BadSignature as exc:
            raise Http404 from exc

        if not isinstance(payload, dict) or payload.get("payment_id") != payment.payment_id:
            raise Http404

        return payment

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        payment = self.object
        context["result_state"] = {
            Payment.Status.SUCCESS: "success",
            Payment.Status.PENDING: "pending",
            Payment.Status.INITIATING: "pending",
            Payment.Status.UNKNOWN: "pending",
            Payment.Status.CANCELLED: "cancelled",
            Payment.Status.FAILED: "failed",
            Payment.Status.EXPIRED: "failed",
        }.get(payment.status, "pending")
        context["result_message"] = {
            Payment.Status.SUCCESS: "Your payment has been verified successfully.",
            Payment.Status.PENDING: "The payment result is being checked. Please do not submit another payment yet.",
            Payment.Status.INITIATING: "The payment request is being prepared.",
            Payment.Status.UNKNOWN: "The gateway response is uncertain. The store is reconciling this payment.",
            Payment.Status.CANCELLED: "The payment was cancelled. You may retry while the order reservation remains active.",
            Payment.Status.FAILED: "The gateway did not verify this payment. You may retry if your order is still active.",
            Payment.Status.EXPIRED: "This payment attempt has expired.",
            Payment.Status.REFUNDED: "This payment has been refunded.",
        }.get(payment.status, "The payment status is being reviewed.")
        context["needs_review"] = bool(
            payment.status == Payment.Status.SUCCESS and payment.gateway_error_message
        )
        return context
