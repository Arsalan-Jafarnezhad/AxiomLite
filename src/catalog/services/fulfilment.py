"""Carrier-neutral shipment creation and idempotent tracking-event ingestion."""
from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from catalog.models import Order, Shipment, ShipmentEvent


class FulfilmentError(ValueError):
    """Raised when a shipment operation violates order fulfilment rules."""


class ShippingService:
    """Normalize carrier updates into a durable shipment event timeline.

    Carrier-specific adapters should translate their API/webhook payloads to
    the normalized fields accepted by ``record_event``. This service does not
    assume that a particular carrier or label-purchasing API is configured.
    """

    @staticmethod
    @transaction.atomic
    def create_shipment(
        *,
        order_id: str,
        carrier: str,
        tracking_number: str,
        tracking_url: str = "",
        service: str = "",
        estimated_delivery_at=None,
    ) -> Shipment:
        order = Order.objects.select_for_update().get(order_id=order_id)
        if order.status not in {
            Order.Status.PAID, Order.Status.PROCESSING, Order.Status.SHIPPED,
        }:
            raise FulfilmentError("A shipment can only be created for a paid order.")
        carrier = carrier.strip()[:80]
        tracking_number = tracking_number.strip()[:120]
        if not carrier or not tracking_number:
            raise FulfilmentError("Carrier and tracking number are required.")
        try:
            return Shipment.objects.create(
                order=order,
                carrier=carrier,
                service=service.strip()[:80],
                tracking_number=tracking_number,
                tracking_url=tracking_url.strip(),
                estimated_delivery_at=estimated_delivery_at,
            )
        except IntegrityError as exc:
            raise FulfilmentError(
                "This carrier and tracking number are already assigned to a shipment."
            ) from exc

    @staticmethod
    @transaction.atomic
    def record_event(
        *,
        tracking_number: str,
        status: str,
        description: str = "",
        location: str = "",
        occurred_at=None,
        provider_event_id: str = "",
        source: str = ShipmentEvent.Source.MANUAL,
        metadata: dict | None = None,
        carrier: str = "",
    ) -> tuple[ShipmentEvent, bool]:
        normalized_status = str(status).strip().upper()
        allowed = {choice for choice, _label in Shipment.Status.choices}
        if normalized_status not in allowed:
            raise FulfilmentError("Unsupported shipment status.")
        provider_event_id = (provider_event_id or "").strip()[:120]
        lookup = Shipment.objects.filter(tracking_number=tracking_number.strip())
        if carrier:
            lookup = lookup.filter(carrier__iexact=carrier.strip())
        elif lookup.count() > 1:
            raise FulfilmentError("Carrier is required when a tracking number is ambiguous.")
        shipment_ref = lookup.values_list("pk", flat=True).first()
        if shipment_ref is None:
            raise Shipment.DoesNotExist("Shipment was not found.")

        # Lock order before shipment to keep lock acquisition consistent with
        # shipment creation and other order-fulfilment operations.
        shipment_snapshot = Shipment.objects.only("order_id").get(pk=shipment_ref)
        Order.objects.select_for_update().get(pk=shipment_snapshot.order_id)
        shipment = Shipment.objects.select_for_update().get(pk=shipment_ref)

        if provider_event_id:
            existing = ShipmentEvent.objects.filter(
                shipment=shipment, provider_event_id=provider_event_id
            ).first()
            if existing:
                return existing, False

        occurred_at = occurred_at or timezone.now()
        try:
            # A nested savepoint keeps the outer transaction usable when a
            # concurrent webhook wins the unique event-key race.
            with transaction.atomic():
                event = ShipmentEvent.objects.create(
                    shipment=shipment,
                    provider_event_id=provider_event_id.strip()[:120],
                    status=normalized_status,
                    description=description.strip()[:500],
                    location=location.strip()[:180],
                    occurred_at=occurred_at,
                    source=source,
                    metadata=metadata if isinstance(metadata, dict) else {},
                )
        except IntegrityError:
            # The unique provider event key is the final guard for concurrent
            # webhook deliveries. Fetch the winner rather than applying twice.
            if not provider_event_id:
                raise
            existing = ShipmentEvent.objects.get(
                shipment=shipment, provider_event_id=provider_event_id
            )
            return existing, False

        # Out-of-order carrier callbacks are retained in history but never
        # regress the current shipment status.
        if shipment.last_event_at is None or occurred_at >= shipment.last_event_at:
            shipment.status = normalized_status
            shipment.last_event_at = occurred_at
            update_fields = ["status", "last_event_at", "modified"]
            if normalized_status in {
                Shipment.Status.PICKED_UP,
                Shipment.Status.IN_TRANSIT,
                Shipment.Status.OUT_FOR_DELIVERY,
                Shipment.Status.DELIVERED,
            }:
                order = Order.objects.select_for_update().get(pk=shipment.order_id)
                if shipment.shipped_at is None:
                    shipment.shipped_at = occurred_at
                    update_fields.append("shipped_at")
                if order.status in {Order.Status.PAID, Order.Status.PROCESSING}:
                    order.mark_as_shipped()
            if normalized_status == Shipment.Status.DELIVERED:
                shipment.delivered_at = occurred_at
                update_fields.append("delivered_at")
            shipment.save(update_fields=update_fields)

            if normalized_status == Shipment.Status.DELIVERED:
                order = Order.objects.select_for_update().get(pk=shipment.order_id)
                all_delivered = not order.shipments.exclude(
                    status=Shipment.Status.DELIVERED
                ).exists()
                if all_delivered and order.status == Order.Status.SHIPPED:
                    order.mark_as_delivered()

        return event, True
