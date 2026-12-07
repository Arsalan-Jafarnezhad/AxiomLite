"""Periodic payment reconciliation and stock-reservation expiry tasks."""
from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from catalog.models import Order, Payment, StockReservation
from catalog.services.inventory import release_order_reservations
from catalog.services.payments.service import PaymentService


@shared_task(ignore_result=True)
def reconcile_pending_payments(age_minutes: int = 2, batch_size: int = 200) -> int:
    """Re-verify expired authorities, including cancelled/failed attempts.

    Callback query parameters are not trusted as proof of non-payment. A status
    such as NOK can mark an attempt cancelled in the UI, but its authority is
    verified again before an order is finally expired or another charge is
    initiated. A request timeout that never returned an authority cannot be
    queried via the verification endpoint and remains UNKNOWN for manual review.
    """
    now = timezone.now()
    cutoff = now - timedelta(minutes=max(1, age_minutes))
    payment_ids = list(
        Payment.objects.filter(
            status__in=(
                Payment.Status.PENDING,
                Payment.Status.UNKNOWN,
                Payment.Status.FAILED,
                Payment.Status.CANCELLED,
                Payment.Status.EXPIRED,
            ),
            authority__isnull=False,
            expires_at__lte=now,
        ).filter(
            Q(verification_attempted_at__isnull=True, payment_request_time__lte=cutoff)
            | Q(verification_attempted_at__lte=cutoff)
        ).order_by("expires_at").values_list("pk", flat=True)[:batch_size]
    )

    processed = 0
    for payment_id in payment_ids:
        payment = Payment.objects.filter(pk=payment_id).only("authority").first()
        if payment and payment.authority:
            PaymentService.handle_callback(status="OK", authority=payment.authority)
            processed += 1
    return processed


@shared_task(ignore_result=True)
def expire_pending_orders(batch_size: int = 200) -> int:
    """Release reservations only after every payment attempt is terminal.

    Before expiring a reservation, expired authorities are verified once more.
    Unknown outcomes keep the reservation held so a potentially paid order is
    never released as unpaid merely because the callback was delayed.
    """
    now = timezone.now()
    order_ids = list(
        Order.objects.filter(
            status=Order.Status.PENDING_PAYMENT,
            stock_reservations__status=StockReservation.Status.RESERVED,
            stock_reservations__expires_at__lte=now,
        ).distinct().values_list("pk", flat=True)[:batch_size]
    )

    expired_count = 0
    active_statuses = {
        Payment.Status.INITIATING,
        Payment.Status.PENDING,
        Payment.Status.UNKNOWN,
        Payment.Status.SUCCESS,
    }

    for order_id in order_ids:
        attempts = Payment.objects.filter(
            order_id=order_id,
            status__in=(
                Payment.Status.PENDING,
                Payment.Status.UNKNOWN,
                Payment.Status.FAILED,
                Payment.Status.CANCELLED,
                Payment.Status.EXPIRED,
            ),
            authority__isnull=False,
            expires_at__lte=now,
        ).exclude(authority="").values_list("authority", flat=True)
        for authority in attempts:
            PaymentService.handle_callback(status="OK", authority=authority)

        with transaction.atomic():
            order = Order.objects.select_for_update().filter(pk=order_id).first()
            if order is None or order.status != Order.Status.PENDING_PAYMENT:
                continue

            payment_attempts = list(order.payments.select_for_update())
            has_active_attempt = any(
                payment.status in active_statuses
                or (
                    payment.status in {
                        Payment.Status.FAILED,
                        Payment.Status.CANCELLED,
                        Payment.Status.EXPIRED,
                    }
                    and bool(payment.authority)
                    and payment.expires_at is not None
                    and payment.expires_at > now
                )
                for payment in payment_attempts
            )
            if has_active_attempt:
                continue

            if order.mark_as_cancelled():
                release_order_reservations(order, expired=True)
                expired_count += 1

    return expired_count
