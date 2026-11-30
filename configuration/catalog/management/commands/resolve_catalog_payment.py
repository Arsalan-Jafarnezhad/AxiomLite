"""Resolve an UNKNOWN payment only after checking ZarinPal's merchant panel."""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from catalog.models import Order, Payment
from catalog.services.inventory import release_order_reservations


class Command(BaseCommand):
    help = (
        "Mark an UNKNOWN payment as confirmed unpaid after an operator has "
        "checked the ZarinPal merchant panel. This never marks a payment paid."
    )

    def add_arguments(self, parser):
        parser.add_argument("payment_id")
        parser.add_argument(
            "--confirm-not-paid",
            action="store_true",
            help="Required confirmation that the merchant panel shows no successful charge.",
        )

    def handle(self, *args, **options):
        if not options["confirm_not_paid"]:
            raise CommandError(
                "Check the ZarinPal merchant panel first, then pass --confirm-not-paid."
            )

        payment_id = options["payment_id"]
        try:
            payment_ref = Payment.objects.only("pk", "order_id", "authority").get(payment_id=payment_id)
        except Payment.DoesNotExist as exc:
            raise CommandError("Payment attempt was not found.") from exc

        if payment_ref.authority:
            raise CommandError(
                "This attempt has a gateway authority and must be verified through ZarinPal. "
                "Use the payment reconciliation task or callback; manual resolution is only "
                "for UNKNOWN/INITIATING attempts that never received an authority."
            )

        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=payment_ref.order_id)
            payment = Payment.objects.select_for_update().get(pk=payment_ref.pk)
            if payment.status not in {Payment.Status.UNKNOWN, Payment.Status.INITIATING}:
                raise CommandError("Only UNKNOWN or interrupted INITIATING attempts can be manually resolved.")
            if payment.authority:
                raise CommandError("The payment authority appeared during reconciliation; verify through ZarinPal.")

            payment.status = Payment.Status.FAILED
            payment.failed_at = timezone.now()
            payment.failure_reason = (
                "Manually reconciled: operator confirmed in the ZarinPal merchant panel "
                "that this payment was not charged."
            )
            payment.gateway_error_message = payment.failure_reason
            payment.save(update_fields=[
                "status", "failed_at", "failure_reason", "gateway_error_message", "modified"
            ])

            active = order.payments.exclude(pk=payment.pk).filter(
                status__in=(
                    Payment.Status.INITIATING,
                    Payment.Status.PENDING,
                    Payment.Status.UNKNOWN,
                    Payment.Status.SUCCESS,
                )
            ).exists()
            if order.status == Order.Status.PENDING_PAYMENT and not active:
                if order.mark_as_cancelled():
                    release_order_reservations(order, expired=True)

        self.stdout.write(self.style.SUCCESS(
            f"Payment {payment.payment_id} was marked failed after manual unpaid confirmation."
        ))
