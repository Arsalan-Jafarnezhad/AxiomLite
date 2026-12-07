"""
catalog/urls.py

Include this in your project urls.py with:

    path("catalog/", include("catalog.urls", namespace="catalog")),

Note: Product/Order/Payment already expose ``panel_url`` / ``absolute_url``
properties on the model pointing at ``catalog:product-detail-panel`` etc.
Those "panel" endpoints (for HTMX/off-canvas previews) are NOT redefined
here to avoid duplicating full pages — point them at the same DetailView,
just add a second path + a lightweight partial template if you need a true
side-panel later.
"""

from django.urls import path

from django.views.generic.base import RedirectView
from django.contrib.admin.views.decorators import staff_member_required
from catalog.views import views
from catalog.views.storefront import StorefrontIndexView, StorefrontProductDetailView
from catalog.views.cart import CartView, CartAddView, CartUpdateView, CartRemoveView, CartClearView
from catalog.views.checkout import CheckoutView, PaymentRetryView
from catalog.views.payments import ZarinPalCallbackView, PaymentResultView
from catalog.views.customer import CustomerOrderListView
from catalog.views.experience import (
    CartCouponRemoveView,
    CustomerAddressCreateView,
    CustomerAddressDeleteView,
    CustomerAddressListView,
    CustomerAddressSetDefaultView,
    CustomerAddressUpdateView,
    CustomerOrderDetailView,
    CustomerPaymentHistoryView,
    CustomerPaymentReceiptView,
    StorefrontIndexView,
)
from catalog.views.fulfilment import (
    InvoiceDetailView,
    InvoiceGenerateView,
    OrderNoteCreateView,
    RefundReconcileView,
    RefundRequestView,
    ShipmentCreateView,
    ShipmentEventCreateView,
    ShippingWebhookView,
)

app_name = "catalog"

urlpatterns = [
    path("store/products/<slug:slug>/", RedirectView.as_view(pattern_name="catalog:storefront-product-detail", permanent=True), name="storefront-product-detail-legacy"),
    path("store/", RedirectView.as_view(pattern_name="catalog:storefront", permanent=True, query_string=True), name="storefront-legacy"),
    path("products/<slug:slug>/delete/", RedirectView.as_view(pattern_name="catalog:product-delete", permanent=True), name="product-delete-legacy"),
    path("products/<slug:slug>/edit/", RedirectView.as_view(pattern_name="catalog:product-update", permanent=True), name="product-update-legacy"),
    path("products/<slug:slug>/panel/", RedirectView.as_view(pattern_name="catalog:product-detail-panel", permanent=True), name="product-detail-panel-legacy"),
    path("products/add/", RedirectView.as_view(pattern_name="catalog:product-create", permanent=True), name="product-create-legacy"),
    path("", views.CatalogIndexView.as_view(), name="index"),

    # ── Customer storefront ──────────────────────────────────────────────
    path("products/", StorefrontIndexView.as_view(), name="storefront"),
    path("products/<slug:slug>/", StorefrontProductDetailView.as_view(), name="storefront-product-detail"),
    path("cart/", CartView.as_view(), name="cart"),
    path("cart/add/<int:product_id>/", CartAddView.as_view(), name="cart-add"),
    path("cart/update/<int:product_id>/", CartUpdateView.as_view(), name="cart-update"),
    path("cart/remove/<int:product_id>/", CartRemoveView.as_view(), name="cart-remove"),
    path("cart/clear/", CartClearView.as_view(), name="cart-clear"),
    path("cart/coupon/remove/", CartCouponRemoveView.as_view(), name="cart-coupon-remove"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("orders/mine/", CustomerOrderListView.as_view(), name="customer-order-list"),
    path("orders/mine/<str:order_id>/", CustomerOrderDetailView.as_view(), name="customer-order-detail"),
    path("orders/mine/<str:order_id>/pay/", PaymentRetryView.as_view(), name="payment-retry"),
    path("addresses/", CustomerAddressListView.as_view(), name="customer-address-list"),
    path("addresses/add/", CustomerAddressCreateView.as_view(), name="customer-address-create"),
    path("addresses/<int:pk>/edit/", CustomerAddressUpdateView.as_view(), name="customer-address-update"),
    path("addresses/<int:pk>/delete/", CustomerAddressDeleteView.as_view(), name="customer-address-delete"),
    path("addresses/<int:pk>/default/", CustomerAddressSetDefaultView.as_view(), name="customer-address-default"),
    path("payments/mine/", CustomerPaymentHistoryView.as_view(), name="customer-payment-history"),
    path("payments/mine/<str:payment_id>/receipt/", CustomerPaymentReceiptView.as_view(), name="customer-payment-receipt"),
    path("payments/zarinpal/callback/", ZarinPalCallbackView.as_view(), name="zarinpal-callback"),
    path("payments/result/<str:payment_id>/", PaymentResultView.as_view(), name="payment-result"),
    path("shipping/webhooks/events/", ShippingWebhookView.as_view(), name="shipping-webhook"),
    path("orders/<str:order_id>/shipments/add/", ShipmentCreateView.as_view(), name="shipment-create"),
    path("orders/<str:order_id>/shipments/<int:shipment_id>/events/add/", ShipmentEventCreateView.as_view(), name="shipment-event-create"),
    path("orders/<str:order_id>/payments/<str:payment_id>/refunds/add/", RefundRequestView.as_view(), name="refund-request"),
    path("orders/<str:order_id>/refunds/<int:refund_id>/reconcile/", RefundReconcileView.as_view(), name="refund-reconcile"),
    path("orders/<str:order_id>/invoice/", InvoiceGenerateView.as_view(), name="invoice-generate"),
    path("orders/<str:order_id>/notes/add/", OrderNoteCreateView.as_view(), name="order-note-create"),
    path("invoices/<str:invoice_number>/", InvoiceDetailView.as_view(), name="invoice-detail"),
    # ── Category ──────────────────────────────────────────────────────────
    path("categories/", views.CategoryListView.as_view(), name="category-list"),
    path("categories/add/", views.CategoryCreateView.as_view(), name="category-create"),
    path("categories/<slug:slug>/", views.CategoryDetailView.as_view(), name="category-detail"),
    path("categories/<slug:slug>/edit/", views.CategoryUpdateView.as_view(), name="category-update"),
    path("categories/<slug:slug>/delete/", views.CategoryDeleteView.as_view(), name="category-delete"),

    # ── Product ───────────────────────────────────────────────────────────
    path("manage/products/", staff_member_required(views.ProductListView.as_view()), name="product-list"),
    path("manage/products/add/", staff_member_required(views.ProductCreateView.as_view()), name="product-create"),
    path("manage/products/<slug:slug>/", staff_member_required(views.ProductDetailView.as_view()), name="product-detail"),
    path("manage/products/<slug:slug>/panel/", staff_member_required(views.ProductDetailView.as_view()), name="product-detail-panel"),
    path("manage/products/<slug:slug>/edit/", staff_member_required(views.ProductUpdateView.as_view()), name="product-update"),
    path("manage/products/<slug:slug>/delete/", staff_member_required(views.ProductDeleteView.as_view()), name="product-delete"),

    # ── Product Comments ──────────────────────────────────────────────────
    path("comments/", views.ProductCommentListView.as_view(), name="comment-list"),
    path("comments/add/", views.ProductCommentCreateView.as_view(), name="comment-create"),
    path("comments/<int:pk>/", views.ProductCommentDetailView.as_view(), name="comment-detail"),
    path("comments/<int:pk>/edit/", views.ProductCommentUpdateView.as_view(), name="comment-update"),
    path("comments/<int:pk>/delete/", views.ProductCommentDeleteView.as_view(), name="comment-delete"),

    # ── Order ─────────────────────────────────────────────────────────────
    path("orders/", views.OrderListView.as_view(), name="order-list"),
    path("orders/add/", views.OrderCreateView.as_view(), name="order-create"),
    path("orders/<str:order_id>/", views.OrderDetailView.as_view(), name="order-detail"),
    path("orders/<str:order_id>/panel/", views.OrderDetailView.as_view(), name="order-detail-panel"),
    path("orders/<str:order_id>/edit/", views.OrderUpdateView.as_view(), name="order-update"),
    path("orders/<str:order_id>/delete/", views.OrderDeleteView.as_view(), name="order-delete"),
    path(
        "orders/<str:order_id>/transition/<str:action>/",
        views.OrderStatusTransitionView.as_view(),
        name="order-transition",
    ),

    # ── Order Items ───────────────────────────────────────────────────────
    path("order-items/", views.OrderItemListView.as_view(), name="orderitem-list"),
    path("order-items/add/", views.OrderItemCreateView.as_view(), name="orderitem-create"),
    path("order-items/<int:pk>/", views.OrderItemDetailView.as_view(), name="orderitem-detail"),
    path("order-items/<int:pk>/edit/", views.OrderItemUpdateView.as_view(), name="orderitem-update"),
    path("order-items/<int:pk>/delete/", views.OrderItemDeleteView.as_view(), name="orderitem-delete"),

    # ── Discount Codes ────────────────────────────────────────────────────
    path("offcodes/", views.OffCodeListView.as_view(), name="offcode-list"),
    path("offcodes/add/", views.OffCodeCreateView.as_view(), name="offcode-create"),
    path("offcodes/<int:pk>/", views.OffCodeDetailView.as_view(), name="offcode-detail"),
    path("offcodes/<int:pk>/edit/", views.OffCodeUpdateView.as_view(), name="offcode-update"),
    path("offcodes/<int:pk>/delete/", views.OffCodeDeleteView.as_view(), name="offcode-delete"),

    # ── Payments ──────────────────────────────────────────────────────────
    # No create URL on purpose: Payments are created by the checkout flow.
    path("payments/", views.PaymentListView.as_view(), name="payment-list"),
    path("payments/<str:payment_id>/", views.PaymentDetailView.as_view(), name="payment-detail"),
    path("payments/<str:payment_id>/panel/", views.PaymentDetailView.as_view(), name="payment-detail-panel"),
    path("payments/<str:payment_id>/edit/", views.PaymentUpdateView.as_view(), name="payment-update"),
    path("payments/<str:payment_id>/delete/", views.PaymentDeleteView.as_view(), name="payment-delete"),

    # ── Specs (single resource, spec_type in the URL) ────────────────────
    path("specs/<str:spec_type>/", views.SpecListView.as_view(), name="spec-list"),
    path("specs/<str:spec_type>/add/", views.SpecCreateView.as_view(), name="spec-create"),
    path("specs/<str:spec_type>/<int:pk>/", views.SpecDetailView.as_view(), name="spec-detail"),
    path("specs/<str:spec_type>/<int:pk>/edit/", views.SpecUpdateView.as_view(), name="spec-update"),
    path("specs/<str:spec_type>/<int:pk>/delete/", views.SpecDeleteView.as_view(), name="spec-delete"),
]
