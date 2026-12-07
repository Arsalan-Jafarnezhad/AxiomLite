"""Staff fulfilment actions, customer invoices, and signed carrier webhooks."""
from __future__ import annotations

import hashlib
import hmac
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import DetailView, FormView

from catalog.fulfilment_forms import (
    OrderNoteForm,
    RefundRequestForm,
    ShipmentCreateForm,
    ShipmentEventForm,
)
from catalog.models import Invoice, Order, OrderNote, Refund, Shipment, ShipmentEvent
from catalog.services.fulfilment import FulfilmentError, ShippingService
from catalog.services.invoices import InvoiceError, InvoiceService
from catalog.services.refunds import RefundError, RefundService


def _order_redirect(order_id: str):
    return redirect("catalog:order-detail", order_id=order_id)


class StaffOrderActionMixin(LoginRequiredMixin, PermissionRequiredMixin):
    order_id_url_kwarg = "order_id"

    def get_order(self) -> Order:
        if not hasattr(self, "_order"):
            self._order = get_object_or_404(
                Order.objects.select_related("user"),
                order_id=self.kwargs[self.order_id_url_kwarg],
            )
        return self._order


class ShipmentCreateView(StaffOrderActionMixin, FormView):
    form_class = ShipmentCreateForm
    template_name = "catalog/fulfilment/operation_form.html"
    permission_required = "catalog.add_shipment"

    def form_valid(self, form):
        try:
            shipment = ShippingService.create_shipment(
                order_id=self.get_order().order_id,
                **form.cleaned_data,
            )
        except FulfilmentError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(self.request, f"Shipment {shipment.tracking_number} was recorded.")
        return _order_redirect(self.get_order().order_id)


class ShipmentEventCreateView(StaffOrderActionMixin, FormView):
    form_class = ShipmentEventForm
    template_name = "catalog/fulfilment/operation_form.html"
    permission_required = "catalog.add_shipmentevent"

    def form_valid(self, form):
        shipment = get_object_or_404(
            Shipment, pk=self.kwargs["shipment_id"], order=self.get_order()
        )
        data = form.cleaned_data
        try:
            _event, created = ShippingService.record_event(
                tracking_number=shipment.tracking_number,
                carrier=shipment.carrier,
                status=data["status"],
                description=data["description"],
                location=data["location"],
                occurred_at=data["occurred_at"],
                provider_event_id=data["provider_event_id"],
                source=ShipmentEvent.Source.MANUAL,
            )
        except FulfilmentError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        messages.success(
            self.request,
            "Tracking event recorded." if created else "This tracking event was already recorded.",
        )
        return _order_redirect(self.get_order().order_id)


class RefundRequestView(StaffOrderActionMixin, FormView):
    form_class = RefundRequestForm
    template_name = "catalog/fulfilment/operation_form.html"
    permission_required = "catalog.add_refund"

    def form_valid(self, form):
        payment = get_object_or_404(
            self.get_order().payments.all(), payment_id=self.kwargs["payment_id"]
        )
        try:
            refund = RefundService.request(
                payment_id=payment.payment_id,
                amount=form.cleaned_data["amount"],
                reason=form.cleaned_data["reason"],
                requested_by=self.request.user,
                idempotency_key=form.cleaned_data["idempotency_key"],
            )
        except RefundError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
        if refund.status == Refund.Status.UNKNOWN:
            messages.warning(
                self.request,
                "The refund outcome is unknown. Do not submit another refund; reconcile this request first.",
            )
        else:
            messages.success(self.request, f"Refund request recorded ({refund.get_status_display()}).")
        return _order_redirect(self.get_order().order_id)


class RefundReconcileView(StaffOrderActionMixin, View):
    http_method_names = ["post"]
    permission_required = "catalog.change_refund"

    def post(self, request, order_id, refund_id):
        refund = get_object_or_404(Refund, pk=refund_id, order=self.get_order())
        if not refund.provider_reference:
            provider_reference = request.POST.get("provider_reference", "").strip()
            if not provider_reference or len(provider_reference) > 120:
                messages.error(
                    request,
                    (
                        "Look up this refund in the ZarinPal merchant portal and enter "
                        "its provider refund ID before reconciliation."
                    ),
                )
                return _order_redirect(order_id)
            refund.provider_reference = provider_reference
            refund.save(update_fields=("provider_reference", "modified"))
        try:
            refund = RefundService.reconcile(refund.pk)
        except RefundError as exc:
            messages.error(request, str(exc))
        else:
            messages.info(request, f"Refund status: {refund.get_status_display()}.")
        return _order_redirect(order_id)


class InvoiceGenerateView(StaffOrderActionMixin, View):
    http_method_names = ["post"]
    permission_required = "catalog.add_invoice"

    def post(self, request, order_id):
        try:
            invoice, created = InvoiceService.issue(order_id=self.get_order().order_id)
        except InvoiceError as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, "Invoice issued." if created else "The invoice already exists.")
            return redirect("catalog:invoice-detail", invoice_number=invoice.invoice_number)
        return _order_redirect(order_id)


class InvoiceDetailView(LoginRequiredMixin, DetailView):
    model = Invoice
    template_name = "catalog/fulfilment/invoice_detail.html"
    context_object_name = "invoice"
    slug_field = "invoice_number"
    slug_url_kwarg = "invoice_number"

    def get_queryset(self):
        queryset = Invoice.objects.select_related("order", "order__user")
        user = self.request.user
        if user.is_staff and user.has_perm("catalog.view_invoice"):
            return queryset
        return queryset.filter(order__user=user)


class OrderNoteCreateView(StaffOrderActionMixin, FormView):
    form_class = OrderNoteForm
    template_name = "catalog/fulfilment/operation_form.html"
    permission_required = "catalog.add_ordernote"

    def form_valid(self, form):
        OrderNote.objects.create(
            order=self.get_order(), author=self.request.user,
            body=form.cleaned_data["body"],
        )
        messages.success(self.request, "Internal order note added.")
        return _order_redirect(self.get_order().order_id)


@method_decorator(csrf_exempt, name="dispatch")
class ShippingWebhookView(View):
    """Accept signed, normalized carrier events; never trust unsigned callbacks."""
    http_method_names = ["post"]

    def post(self, request):
        secret = str(getattr(settings, "CATALOG_SHIPPING_WEBHOOK_SECRET", "") or "")
        if not secret:
            return JsonResponse({"detail": "Webhook integration is not configured."}, status=503)
        maximum = int(getattr(settings, "CATALOG_SHIPPING_WEBHOOK_MAX_BYTES", 65536))
        if len(request.body) > maximum:
            return JsonResponse({"detail": "Payload is too large."}, status=413)
        supplied = request.headers.get("X-AxiomLite-Signature", "").strip()
        if supplied.startswith("sha256="):
            supplied = supplied[7:]
        expected = hmac.new(secret.encode(), request.body, hashlib.sha256).hexdigest()
        if not supplied or not hmac.compare_digest(supplied, expected):
            return JsonResponse({"detail": "Invalid signature."}, status=401)
        try:
            payload = json.loads(request.body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"detail": "Invalid JSON payload."}, status=400)
        if not isinstance(payload, dict):
            return JsonResponse({"detail": "A JSON object is required."}, status=400)

        event_id = str(payload.get("event_id", "")).strip()
        tracking_number = str(payload.get("tracking_number", "")).strip()
        status = str(payload.get("status", "")).strip().upper()
        if not event_id or not tracking_number or not status:
            return JsonResponse({"detail": "event_id, tracking_number, and status are required."}, status=400)
        occurred_at = parse_datetime(str(payload.get("occurred_at", "")))
        if occurred_at is None:
            return JsonResponse({"detail": "occurred_at must be an ISO-8601 datetime."}, status=400)
        if timezone.is_naive(occurred_at):
            occurred_at = timezone.make_aware(occurred_at, timezone.get_current_timezone())
        try:
            _event, created = ShippingService.record_event(
                tracking_number=tracking_number,
                carrier=str(payload.get("carrier", "")),
                status=status,
                description=str(payload.get("description", "")),
                location=str(payload.get("location", "")),
                occurred_at=occurred_at,
                provider_event_id=event_id,
                source=ShipmentEvent.Source.WEBHOOK,
                metadata={"provider": str(payload.get("provider", ""))[:80]},
            )
        except Shipment.DoesNotExist:
            return JsonResponse({"detail": "Shipment not found."}, status=404)
        except (FulfilmentError, ValueError) as exc:
            return JsonResponse({"detail": str(exc)}, status=400)
        return JsonResponse({"accepted": True, "duplicate": not created}, status=202)
