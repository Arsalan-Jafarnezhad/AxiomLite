"""Django admin configuration for role progression ranks."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from accounts.models import Rank


@admin.register(Rank)
class RankAdmin(ModelAdmin):
    list_display = ("name", "role", "activation_level", "priority")
    list_filter = ("role", "activation_level")
    search_fields = ("name", "description", "role__name", "role__slug")
    autocomplete_fields = ("role",)
    ordering = ("role__name", "-priority", "activation_level")
    readonly_fields = ("public_id", "created_at", "updated_at")
