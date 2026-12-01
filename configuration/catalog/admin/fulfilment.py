"""Read-focused administration for fulfilment and financial audit records."""
from django.contrib import admin
from unfold.admin import ModelAdmin

from catalog.models import Invoice, OrderNote, Refund, Shipment, ShipmentEvent


@admin.register(Shipment)
class ShipmentAdmin(ModelAdmin):
    list_display = ("tracking_number", "order", "carrier", "status", "shipped_at", "delivered_at")
    list_filter = ("carrier", "status", "created")
    search_fields = ("tracking_number", "order__order_id", "order__user__email")
    autocomplete_fields = ("order",)
    readonly_fields = tuple(field.name for field in Shipment._meta.fields)
    list_select_related = ("order", "order__user")
    ordering = ("-created",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ShipmentEvent)
class ShipmentEventAdmin(ModelAdmin):
    list_display = ("shipment", "status", "source", "location", "occurred_at")
    list_filter = ("status", "source", "occurred_at")
    search_fields = ("shipment__tracking_number", "shipment__order__order_id", "provider_event_id")
    readonly_fields = tuple(field.name for field in ShipmentEvent._meta.fields)
    list_select_related = ("shipment", "shipment__order")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Refund)
class RefundAdmin(ModelAdmin):
    list_display = ("id", "order", "payment", "amount", "status", "provider_reference", "requested_at")
    list_filter = ("status", "requested_at", "processed_at")
    search_fields = ("order__order_id", "payment__payment_id", "provider_reference", "reason")
    list_select_related = ("order", "payment", "requested_by")
    readonly_fields = tuple(field.name for field in Refund._meta.fields)
    ordering = ("-created",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(ModelAdmin):
    list_display = ("invoice_number", "order", "customer_name", "total_amount", "status", "issued_at")
    list_filter = ("status", "issued_at")
    search_fields = ("invoice_number", "order__order_id", "customer_name", "customer_email")
    list_select_related = ("order", "order__user")
    readonly_fields = tuple(field.name for field in Invoice._meta.fields)
    ordering = ("-issued_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(OrderNote)
class OrderNoteAdmin(ModelAdmin):
    list_display = ("order", "author", "created")
    search_fields = ("order__order_id", "author__username", "body")
    readonly_fields = tuple(field.name for field in OrderNote._meta.fields)
    list_select_related = ("order", "author")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
