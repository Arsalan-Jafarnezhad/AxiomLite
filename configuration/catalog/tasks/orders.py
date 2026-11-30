"""Customer order notifications sent through Django's configured email backend."""
from __future__ import annotations

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from catalog.models import Order, Payment

logger = logging.getLogger(__name__)

_EVENT_COPY = {
    "payment_success": (
        "Payment confirmed",
        "Your payment has been verified and your order is now confirmed.",
    ),
    "processing": (
        "Your order is being prepared",
        "Your order has entered the processing stage.",
    ),
    "shipped": (
        "Your order has shipped",
        "Your order has been marked as shipped.",
    ),
    "delivered": (
        "Your order was delivered",
        "Your order has been marked as delivered.",
    ),
    "cancelled": (
        "Your order was cancelled",
        "Your order has been cancelled.",
    ),
}


@shared_task(
    ignore_result=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def send_order_notification(order_pk: str, event: str) -> bool:
    """Send a transactional order email when notifications are configured."""
    if not getattr(settings, "CATALOG_EMAIL_NOTIFICATIONS_ENABLED", False):
        logger.info(
            "Catalog email notifications are disabled: order_pk=%s event=%s",
            order_pk,
            event,
        )
        return False

    try:
        order = Order.objects.select_related("user").get(pk=order_pk)
    except Order.DoesNotExist:
        logger.warning("Cannot send catalog notification; order does not exist: %s", order_pk)
        return False

    recipient = (order.user.email or "").strip()
    if not recipient:
        logger.info("Skipping order notification without customer email: order=%s", order.order_id)
        return False

    subject_suffix, message = _EVENT_COPY.get(
        event,
        ("Order update", "There has been an update to your order."),
    )
    subject = f"{subject_suffix} — {order.order_id}"
    amount = order.final_amount_display
    if event == "payment_success":
        successful_payment = order.payments.filter(
            status=Payment.Status.SUCCESS
        ).order_by("-attempt_number", "-created").first()
        if successful_payment is not None:
            amount = successful_payment.amount_display

    customer_name = (
        getattr(order.user, "first_name", "") or
        getattr(order.user, "username", str(order.user))
    )
    body = (
        f"Hello {customer_name},\n\n"
        f"{message}\n\n"
        f"Order reference: {order.order_id}\n"
        f"Current order status: {order.get_status_display()}\n"
        f"Order amount: {amount}\n\n"
        "This is an automated message from the store."
    )
    sender = getattr(settings, "DEFAULT_FROM_EMAIL", "") or None
    send_mail(
        subject=subject,
        message=body,
        from_email=sender,
        recipient_list=[recipient],
        fail_silently=False,
    )
    logger.info("Catalog order notification sent: order=%s event=%s", order.order_id, event)
    return True
