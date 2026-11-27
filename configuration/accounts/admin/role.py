"""Django admin configuration for authorization roles."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from accounts.models import Role


@admin.register(Role)
class RoleAdmin(ModelAdmin):
    list_display = (
        "name",
        "slug",
        "is_active",
        "is_official",
        "is_default",
        "priority",
        "user_count",
    )
    list_filter = ("is_active", "is_official", "is_default")
    search_fields = ("name", "slug", "description")
    filter_horizontal = ("permissions",)
    ordering = ("-priority", "name")
    readonly_fields = ("public_id", "created_at", "updated_at")
