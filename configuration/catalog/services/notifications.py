"""Safe, post-commit dispatch helpers for customer notifications."""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def queue_order_notification(order_pk: int, event: str) -> None:
    """Queue an order notification without making a committed write fail."""
    try:
        from catalog.tasks.orders import send_order_notification
        send_order_notification.delay(str(order_pk), event)
    except Exception:
        logger.exception(
            "Unable to queue order notification: order_pk=%s event=%s",
            order_pk,
            event,
        )
