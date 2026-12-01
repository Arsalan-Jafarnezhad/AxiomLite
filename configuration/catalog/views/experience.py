"""Customer-facing discovery, address-book, order and payment views."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from catalog.address_forms import SavedAddressForm
from catalog.models import Order, Payment, SavedAddress
from catalog.views.customer import CustomerOrderDetailView as BaseCustomerOrderDetailView
from catalog.views.storefront import StorefrontIndexView as BaseStorefrontIndexView


class StorefrontIndexView(BaseStorefrontIndexView):
    """Add stable, query-string-driven sorting to the existing product search."""

    SORT_OPTIONS = {
        "newest": ("-created",),
        "popular": ("-selling_count", "-created"),
        "top-rated": ("-average_rating", "-rating_count", "-created"),
        "name": ("name",),
    }

    def get_queryset(self):
        queryset = super().get_queryset()
        selected_sort = self.request.GET.get("sort", "newest")
        ordering = self.SORT_OPTIONS.get(selected_sort, self.SORT_OPTIONS["newest"])
        return queryset.order_by(*ordering)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        selected_sort = self.request.GET.get("sort", "newest")
        context["selected_sort"] = (
            selected_sort if selected_sort in self.SORT_OPTIONS else "newest"
        )
        return context


@method_decorator(require_POST, name="dispatch")
class CartCouponRemoveView(View):
    """Remove a session coupon without modifying the customer's cart."""

    def post(self, request):
        request.session.pop("catalog_cart_coupon", None)
        request.session.modified = True
        messages.success(request, "The discount code was removed from your cart.")
        return redirect("catalog:cart")


class CustomerAddressListView(LoginRequiredMixin, ListView):
    model = SavedAddress
    template_name = "catalog/customer/address_list.html"
    context_object_name = "addresses"

    def get_queryset(self):
        return SavedAddress.objects.filter(user=self.request.user)


class CustomerAddressCreateView(LoginRequiredMixin, CreateView):
    model = SavedAddress
    form_class = SavedAddressForm
    template_name = "catalog/customer/address_form.html"
    success_url = reverse_lazy("catalog:customer-address-list")

    def form_valid(self, form):
        form.instance.user = self.request.user
        with transaction.atomic():
            has_address = SavedAddress.objects.filter(user=self.request.user).exists()
            if form.cleaned_data.get("is_default") or not has_address:
                SavedAddress.objects.filter(user=self.request.user).update(is_default=False)
                form.instance.is_default = True
            return super().form_valid(form)


class CustomerAddressUpdateView(LoginRequiredMixin, UpdateView):
    model = SavedAddress
    form_class = SavedAddressForm
    template_name = "catalog/customer/address_form.html"
    success_url = reverse_lazy("catalog:customer-address-list")

    def get_queryset(self):
        return SavedAddress.objects.filter(user=self.request.user)

    def form_valid(self, form):
        with transaction.atomic():
            if form.cleaned_data.get("is_default"):
                SavedAddress.objects.filter(user=self.request.user).exclude(
                    pk=self.object.pk
                ).update(is_default=False)
            return super().form_valid(form)


class CustomerAddressDeleteView(LoginRequiredMixin, DeleteView):
    model = SavedAddress
    template_name = "catalog/customer/address_confirm_delete.html"
    success_url = reverse_lazy("catalog:customer-address-list")

    def get_queryset(self):
        return SavedAddress.objects.filter(user=self.request.user)


@method_decorator(require_POST, name="dispatch")
class CustomerAddressSetDefaultView(LoginRequiredMixin, View):
    def post(self, request, pk):
        with transaction.atomic():
            address = SavedAddress.objects.select_for_update().filter(
                pk=pk,
                user=request.user,
            ).first()
            if address is None:
                raise Http404
            SavedAddress.objects.filter(user=request.user).update(is_default=False)
            address.is_default = True
            address.save(update_fields=("is_default", "modified_at"))
        messages.success(request, "Your default delivery address was updated.")
        return redirect("catalog:customer-address-list")


class CustomerOrderDetailView(BaseCustomerOrderDetailView):
    """Add a customer-visible progress timeline to the existing order detail."""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        order = self.object
        status = order.status
        successful_payment = next(
            (
                payment
                for payment in context["payments"]
                if payment.status in {Payment.Status.SUCCESS, Payment.Status.REFUNDED}
            ),
            None,
        )
        paid = bool(successful_payment) or status in {
            Order.Status.PAID,
            Order.Status.PROCESSING,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
            Order.Status.REFUNDED,
        }
        processing = status in {
            Order.Status.PROCESSING,
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
            Order.Status.REFUNDED,
        }
        shipped = bool(order.shipped_at) or status in {
            Order.Status.SHIPPED,
            Order.Status.DELIVERED,
            Order.Status.REFUNDED,
        }
        delivered = bool(order.delivered_at) or status == Order.Status.DELIVERED
        context["tracking_cancelled"] = status == Order.Status.CANCELLED
        context["tracking_steps"] = [
            {"label": "Order placed", "complete": True, "date": order.created},
            {
                "label": "Payment confirmed",
                "complete": paid,
                "date": successful_payment.paid_at if successful_payment else None,
            },
            {"label": "Processing", "complete": processing, "date": None},
            {"label": "Shipped", "complete": shipped, "date": order.shipped_at},
            {"label": "Delivered", "complete": delivered, "date": order.delivered_at},
        ]
        context["shipments"] = order.shipments.prefetch_related("events")
        context["refunds"] = order.refunds.select_related("payment")
        context["invoice"] = getattr(order, "invoice", None)
        return context


class CustomerPaymentHistoryView(LoginRequiredMixin, ListView):
    model = Payment
    template_name = "catalog/customer/payment_history.html"
    context_object_name = "payments"
    paginate_by = 25

    def get_queryset(self):
        return Payment.objects.filter(order__user=self.request.user).select_related(
            "order"
        ).order_by("-created", "-attempt_number")


class CustomerPaymentReceiptView(LoginRequiredMixin, DetailView):
    model = Payment
    template_name = "catalog/customer/payment_receipt.html"
    context_object_name = "payment"
    slug_field = "payment_id"
    slug_url_kwarg = "payment_id"

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user,
            status__in=(Payment.Status.SUCCESS, Payment.Status.REFUNDED),
        ).select_related("order", "order__user")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["items"] = self.object.order.get_items_detail()
        return context

