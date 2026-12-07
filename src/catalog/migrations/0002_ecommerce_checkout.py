# Generated as an additive migration from catalog.0001_initial.
# Existing Payment rows and gateway identifiers are preserved.
from decimal import Decimal

import django.core.validators
import django.db.models.deletion
import django.utils.timezone
from django.db import migrations, models
import djmoney.models.fields
import model_utils.fields



def blank_gateway_ids_to_null(apps, schema_editor):
    Payment = apps.get_model("catalog", "Payment")
    Payment.objects.filter(authority="").update(authority=None)
    Payment.objects.filter(transaction_id="").update(transaction_id=None)


def null_gateway_ids_to_blank(apps, schema_editor):
    # Reverse is best-effort; an older schema's unique blank string supports
    # at most one missing identifier, so preserve NULL for multiple attempts.
    pass


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="payment",
            name="order",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="payments",
                to="catalog.order",
            ),
        ),
        migrations.AlterField(
            model_name="payment",
            name="transaction_id",
            field=models.CharField(
                blank=True,
                null=True,
                unique=True,
                help_text="Gateway-assigned transaction ID.",
                max_length=100,
            ),
        ),
        migrations.AlterField(
            model_name="payment",
            name="authority",
            field=models.CharField(
                blank=True,
                null=True,
                unique=True,
                db_index=True,
                help_text="Zarinpal authority token.",
                max_length=100,
            ),
        ),
        migrations.RunPython(blank_gateway_ids_to_null, null_gateway_ids_to_blank),
        migrations.AlterField(
            model_name="payment",
            name="status",
            field=models.SmallIntegerField(
                choices=[
                    (0, "Pending"),
                    (1, "Success"),
                    (2, "Failed"),
                    (3, "Refunded"),
                    (4, "Cancelled"),
                    (5, "Initiating"),
                    (6, "Outcome Unknown"),
                    (7, "Expired"),
                ],
                db_index=True,
                default=0,
            ),
        ),
        migrations.AlterField(
            model_name="payment",
            name="value_added_tax",
            field=models.DecimalField(
                decimal_places=2,
                default=Decimal("0"),
                max_digits=5,
                validators=[django.core.validators.MinValueValidator(Decimal("0"))],
                help_text="VAT percentage (e.g. 10 for 10%).",
            ),
        ),
        migrations.AddField(
            model_name="payment",
            name="attempt_number",
            field=models.PositiveSmallIntegerField(default=1),
        ),
        migrations.AddField(
            model_name="payment",
            name="expires_at",
            field=models.DateTimeField(blank=True, db_index=True, null=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="failure_reason",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="gateway_error_code",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="payment",
            name="gateway_error_message",
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="verification_attempted_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="payment",
            name="verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="StockReservation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", model_utils.fields.AutoCreatedField(default=django.utils.timezone.now, editable=False, verbose_name="created")),
                ("modified", model_utils.fields.AutoLastModifiedField(default=django.utils.timezone.now, editable=False, verbose_name="modified")),
                ("quantity", models.PositiveIntegerField()),
                ("status", models.CharField(choices=[("RESERVED", "Reserved"), ("COMMITTED", "Committed"), ("RELEASED", "Released"), ("EXPIRED", "Expired")], db_index=True, default="RESERVED", max_length=12)),
                ("expires_at", models.DateTimeField(db_index=True)),
                ("committed_at", models.DateTimeField(blank=True, null=True)),
                ("released_at", models.DateTimeField(blank=True, null=True)),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="stock_reservations", to="catalog.order")),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_reservations", to="catalog.product")),
            ],
            options={
                "verbose_name": "Stock Reservation",
                "verbose_name_plural": "Stock Reservations",
            },
        ),
        migrations.AddConstraint(
            model_name="payment",
            constraint=models.UniqueConstraint(fields=("order", "attempt_number"), name="catalog_unique_payment_attempt_number"),
        ),
        migrations.AddConstraint(
            model_name="stockreservation",
            constraint=models.UniqueConstraint(fields=("order", "product"), name="catalog_unique_order_product_reservation"),
        ),
        migrations.AddConstraint(
            model_name="stockreservation",
            constraint=models.CheckConstraint(condition=models.Q(("quantity__gt", 0)), name="catalog_stock_reservation_quantity_gt_zero"),
        ),
        migrations.AddIndex(
            model_name="stockreservation",
            index=models.Index(fields=["status", "expires_at"], name="catalog_stock_st_exp_idx"),
        ),
        migrations.AddIndex(
            model_name="payment",
            index=models.Index(fields=["status", "expires_at"], name="catalog_pay_st_exp_idx"),
        ),
    ]
