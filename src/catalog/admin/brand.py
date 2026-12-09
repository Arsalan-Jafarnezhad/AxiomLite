"""Unfold administration for product brands."""

from django.contrib import admin
from django.db.models import Count

from unfold.admin import ModelAdmin

from catalog.models import Brand


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_per_page = 30
    ordering = ("sort_order", "name")
    search_fields = ("name", "slug", "description", "public_id")
    list_filter = ("is_active", "created", "modified")
    list_display = (
        "name",
        "slug",
        "is_active",
        "products_count",
        "sort_order",
        "modified",
    )
    list_display_links = ("name",)

    readonly_fields = (
        "public_id_display",
        "meta_title",
        "meta_description",
        "meta_robots",
        "created",
        "modified",
    )

    fieldsets = (
        (
            "Brand",
            {
                "fields": (
                    "name",
                    "slug",
                    "public_id_display",
                    "description",
                    "logo",
                    "website",
                    "is_active",
                    "sort_order",
                ),
            },
        ),
        (
            "SEO Metadata",
            {
                "classes": ("tab",),
                "fields": (
                    "seo_title",
                    "seo_description",
                    "canonical_url",
                    "seo_index",
                    "seo_follow",
                    "meta_title",
                    "meta_description",
                    "meta_robots",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "classes": ("collapse",),
                "fields": ("created", "modified"),
            },
        ),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            product_total=Count("products", distinct=True),
        )

    @admin.display(description="Products", ordering="product_total")
    def products_count(self, obj):
        return obj.product_total
