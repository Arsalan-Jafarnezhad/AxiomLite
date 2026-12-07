"""Session-backed shopping cart operations.

The session stores only product identifiers and quantities. Prices and product
availability are always reloaded from the database before display/checkout.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.http import HttpRequest

from catalog.models import Product

CART_SESSION_KEY = "cart"  # Retains compatibility with the previous Shop cart.
CHECKOUT_SESSION_KEY = "catalog_checkout_token"
MAX_CART_QUANTITY = 99


class CartError(ValueError):
    """Raised when a cart operation violates product or quantity rules."""


class CartService:
    @staticmethod
    def _normalise(raw: Any) -> dict[str, int]:
        if not isinstance(raw, dict):
            return {}
        result: dict[str, int] = {}
        for product_id, quantity in raw.items():
            try:
                product_key = str(int(product_id))
                count = int(quantity)
            except (TypeError, ValueError):
                continue
            if count > 0:
                result[product_key] = min(count, MAX_CART_QUANTITY)
        return result

    @classmethod
    def get(cls, request: HttpRequest) -> dict[str, int]:
        normalised = cls._normalise(request.session.get(CART_SESSION_KEY, {}))
        if normalised != request.session.get(CART_SESSION_KEY, {}):
            request.session[CART_SESSION_KEY] = normalised
        return normalised

    @classmethod
    def save(cls, request: HttpRequest, cart: dict[str, int]) -> dict[str, int]:
        request.session[CART_SESSION_KEY] = cls._normalise(cart)
        request.session.modified = True
        return request.session[CART_SESSION_KEY]

    @classmethod
    def add(cls, request: HttpRequest, product_id: int, quantity: int = 1) -> dict[str, int]:
        if quantity < 1 or quantity > MAX_CART_QUANTITY:
            raise CartError(f"Quantity must be between 1 and {MAX_CART_QUANTITY}.")
        product = Product.objects.filter(pk=product_id).first()
        if product is None or not product.is_available():
            raise CartError("This product is not available.")
        cart = cls.get(request)
        new_quantity = cart.get(str(product.pk), 0) + quantity
        if new_quantity > product.stock:
            raise CartError("The requested quantity exceeds available stock.")
        cart[str(product.pk)] = new_quantity
        request.session.pop(CHECKOUT_SESSION_KEY, None)
        return cls.save(request, cart)

    @classmethod
    def set_quantity(cls, request: HttpRequest, product_id: int, quantity: int) -> dict[str, int]:
        if quantity < 1 or quantity > MAX_CART_QUANTITY:
            raise CartError(f"Quantity must be between 1 and {MAX_CART_QUANTITY}.")
        product = Product.objects.filter(pk=product_id).first()
        if product is None or not product.is_available():
            raise CartError("This product is no longer available.")
        if quantity > product.stock:
            raise CartError("The requested quantity exceeds available stock.")
        cart = cls.get(request)
        if str(product_id) not in cart:
            raise CartError("This product is not in your cart.")
        cart[str(product_id)] = quantity
        request.session.pop(CHECKOUT_SESSION_KEY, None)
        return cls.save(request, cart)

    @classmethod
    def remove(cls, request: HttpRequest, product_id: int) -> dict[str, int]:
        cart = cls.get(request)
        cart.pop(str(product_id), None)
        request.session.pop(CHECKOUT_SESSION_KEY, None)
        return cls.save(request, cart)

    @classmethod
    def clear(cls, request: HttpRequest) -> None:
        request.session[CART_SESSION_KEY] = {}
        request.session.pop("catalog_cart_coupon", None)
        request.session.pop(CHECKOUT_SESSION_KEY, None)
        request.session.modified = True

    @classmethod
    def snapshot(cls, request: HttpRequest) -> dict[str, Any]:
        cart = cls.get(request)
        if not cart:
            return {
                "items": [], "subtotal": Decimal("0"), "total_units": 0,
                "distinct_products": 0, "currency": "IRR", "issues": [],
            }

        ids = [int(key) for key in cart]
        products = Product.objects.filter(pk__in=ids).select_related("category")
        products_by_id = {str(product.pk): product for product in products}
        items: list[dict[str, Any]] = []
        issues: list[str] = []
        subtotal = Decimal("0")
        currencies: set[str] = set()
        valid_cart: dict[str, int] = {}

        for product_id, quantity in cart.items():
            product = products_by_id.get(product_id)
            if product is None or not product.is_available():
                issues.append("An unavailable product was removed from your cart.")
                continue
            if quantity > product.stock:
                quantity = product.stock
                issues.append(f"Quantity for {product.name} was adjusted to available stock.")
            if quantity <= 0:
                continue
            currencies.add(str(product.final_price.currency))
            line_total = (product.final_price.amount * quantity).quantize(Decimal("0.01"))
            subtotal += line_total
            valid_cart[product_id] = quantity
            items.append({
                "product": product,
                "quantity": quantity,
                "unit_price": product.final_price,
                "line_total": line_total,
                "currency": str(product.final_price.currency),
            })

        if valid_cart != cart:
            # Removing unavailable products or reducing quantities changes the
            # cart snapshot, so any previously issued checkout token is stale.
            request.session.pop(CHECKOUT_SESSION_KEY, None)
        cls.save(request, valid_cart)
        currency_mismatch = len(currencies) > 1
        return {
            "items": items,
            "subtotal": None if currency_mismatch else subtotal.quantize(Decimal("0.01")),
            "total_units": sum(valid_cart.values()),
            "distinct_products": len(valid_cart),
            "currency": next(iter(currencies), "IRR") if not currency_mismatch else "",
            "currency_mismatch": currency_mismatch,
            "issues": issues,
        }
