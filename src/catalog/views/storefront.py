"""Public customer-facing product storefront."""
from django.db.models import Q
from django.views.generic import DetailView, ListView

from catalog.models import Category, Product


class StorefrontIndexView(ListView):
    template_name = "catalog/storefront/index.html"
    context_object_name = "products"
    paginate_by = 24

    def get_queryset(self):
        queryset = Product.objects.filter(
            status=Product.Status.ENABLED,
            stock__gt=0,
        ).select_related("category", "user").order_by("-created")
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        if query:
            queryset = queryset.filter(Q(name__icontains=query) | Q(description__icontains=query))
        if category:
            queryset = queryset.filter(category__slug=category)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        context["search_query"] = self.request.GET.get("q", "")
        context["selected_category"] = self.request.GET.get("category", "")
        return context


class StorefrontProductDetailView(DetailView):
    model = Product
    template_name = "catalog/storefront/product_detail.html"
    context_object_name = "product"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Product.objects.filter(status=Product.Status.ENABLED, stock__gt=0).select_related("category", "user")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["comments"] = self.object.comments.filter(is_removed=False).select_related("user")[:10]
        return context
