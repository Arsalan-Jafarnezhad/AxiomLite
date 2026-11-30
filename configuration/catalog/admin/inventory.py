"""Read-only inventory reservation ledger for checkout operations."""
from django.contrib import admin
from unfold.admin import ModelAdmin

from catalog.models import StockReservation


@admin.register(StockReservation)
class StockReservationAdmin(ModelAdmin):
    list_display = ("order", "product", "quantity", "status", "expires_at", "committed_at", "released_at")
    list_filter = ("status", "expires_at", "created")
    search_fields = ("order__order_id", "product__name")
    list_select_related = ("order", "product")
    ordering = ("-created",)
    readonly_fields = (
        "order", "product", "quantity", "status", "expires_at",
        "committed_at", "released_at", "created", "modified",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
