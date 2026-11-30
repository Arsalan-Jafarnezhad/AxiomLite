"""Authenticated customer order history."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import DetailView, ListView

from django.utils import timezone

from catalog.models import Order, Payment, StockReservation


class CustomerOrderListView(LoginRequiredMixin, ListView):
    template_name = "catalog/customer/order_list.html"
    context_object_name = "orders"
    paginate_by = 20

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related("items", "payments").order_by("-created")


class CustomerOrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = "catalog/customer/order_detail.html"
    context_object_name = "order"
    slug_field = "order_id"
    slug_url_kwarg = "order_id"

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related(
            "items__product", "payments", "stock_reservations"
        ).select_related("off_code")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["payments"] = self.object.payments.order_by("-attempt_number", "-created")
        context["latest_payment"] = context["payments"].first()
        context["items"] = self.object.get_items_detail()
        latest = context["latest_payment"]
        has_active_reservation = StockReservation.objects.filter(
            order=self.object,
            status=StockReservation.Status.RESERVED,
            expires_at__gt=timezone.now(),
        ).exists()
        context["can_retry_payment"] = bool(
            self.object.status == Order.Status.PENDING_PAYMENT
            and has_active_reservation
            and (
                latest is None
                or latest.status in {
                    Payment.Status.FAILED,
                    Payment.Status.CANCELLED,
                    Payment.Status.EXPIRED,
                }
            )
        )
        return context
