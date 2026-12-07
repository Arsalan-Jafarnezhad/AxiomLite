# Generated for AxiomLite 0.4.0 fulfilment and operations.
import decimal
import django.conf
import django.core.validators
import django.db.models.deletion
import django.utils.timezone
import catalog.models.fulfilment
import djmoney.models.fields
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0005_saved_address"),
        migrations.swappable_dependency(django.conf.settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="payment",
            name="session_id",
            field=models.CharField(
                blank=True,
                default="",
                help_text="ZarinPal session ID required by its refund API.",
                max_length=128,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="refund_status",
            field=models.CharField(
                choices=[
                    ("NONE", "No refund"),
                    ("PARTIALLY_REFUNDED", "Partially refunded"),
                    ("REFUNDED", "Refunded"),
                ],
                db_index=True,
                default="NONE",
                max_length=24,
            ),
        ),
        migrations.CreateModel(
            name="Shipment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True, verbose_name="created")),
                ("modified", models.DateTimeField(auto_now=True, verbose_name="modified")),
                ("carrier", models.CharField(max_length=80)),
                ("service", models.CharField(blank=True, max_length=80)),
                ("tracking_number", models.CharField(max_length=120)),
                ("tracking_url", models.URLField(blank=True, max_length=500)),
                ("status", models.CharField(choices=[("LABEL_CREATED", "Label created"), ("PICKED_UP", "Picked up"), ("IN_TRANSIT", "In transit"), ("OUT_FOR_DELIVERY", "Out for delivery"), ("DELIVERED", "Delivered"), ("EXCEPTION", "Delivery exception"), ("RETURNED", "Returned"), ("CANCELLED", "Cancelled")], db_index=True, default="LABEL_CREATED", max_length=24)),
                ("estimated_delivery_at", models.DateTimeField(blank=True, null=True)),
                ("shipped_at", models.DateTimeField(blank=True, null=True)),
                ("delivered_at", models.DateTimeField(blank=True, null=True)),
                ("last_event_at", models.DateTimeField(blank=True, null=True)),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="shipments", to="catalog.order")),
            ],
            options={"ordering": ("-created",)},
        ),
        migrations.CreateModel(
            name="ShipmentEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True, verbose_name="created")),
                ("modified", models.DateTimeField(auto_now=True, verbose_name="modified")),
                ("provider_event_id", models.CharField(blank=True, max_length=120)),
                ("status", models.CharField(choices=[("LABEL_CREATED", "Label created"), ("PICKED_UP", "Picked up"), ("IN_TRANSIT", "In transit"), ("OUT_FOR_DELIVERY", "Out for delivery"), ("DELIVERED", "Delivered"), ("EXCEPTION", "Delivery exception"), ("RETURNED", "Returned"), ("CANCELLED", "Cancelled")], max_length=24)),
                ("description", models.CharField(blank=True, max_length=500)),
                ("location", models.CharField(blank=True, max_length=180)),
                ("occurred_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("source", models.CharField(choices=[("MANUAL", "Manual"), ("WEBHOOK", "Webhook"), ("PROVIDER", "Provider API")], default="MANUAL", max_length=12)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("shipment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="events", to="catalog.shipment")),
            ],
            options={"ordering": ("-occurred_at", "-pk")},
        ),
        migrations.CreateModel(
            name="Refund",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True, verbose_name="created")),
                ("modified", models.DateTimeField(auto_now=True, verbose_name="modified")),
                ("amount_currency", djmoney.models.fields.CurrencyField(choices=[('EUR', 'EUR €'), ('IRT', 'IRT T'), ('USD', 'USD $')], default='IRR', editable=False, max_length=3)),
                ("amount", djmoney.models.fields.MoneyField(decimal_places=2, default_currency="IRR", max_digits=14, validators=[django.core.validators.MinValueValidator(decimal.Decimal("0.01"))])),
                ("status", models.CharField(choices=[("REQUESTED", "Requested"), ("PROCESSING", "Processing"), ("SUCCEEDED", "Succeeded"), ("FAILED", "Failed"), ("UNKNOWN", "Outcome unknown")], db_index=True, default="REQUESTED", max_length=12)),
                ("idempotency_key", models.CharField(default=catalog.models.fulfilment.generate_refund_key, editable=False, max_length=32, unique=True)),
                ("provider_reference", models.CharField(blank=True, db_index=True, max_length=120)),
                ("reason", models.CharField(max_length=500)),
                ("failure_reason", models.TextField(blank=True)),
                ("provider_response", models.JSONField(blank=True, default=dict)),
                ("requested_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("processed_at", models.DateTimeField(blank=True, null=True)),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="refunds", to="catalog.order")),
                ("payment", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="refunds", to="catalog.payment")),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="catalog_refund_requests", to=django.conf.settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created",)},
        ),
        migrations.CreateModel(
            name="Invoice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True, verbose_name="created")),
                ("modified", models.DateTimeField(auto_now=True, verbose_name="modified")),
                ("invoice_number", models.CharField(default=catalog.models.fulfilment.generate_invoice_number, editable=False, max_length=32, unique=True)),
                ("currency", models.CharField(default="IRR", max_length=3)),
                ("subtotal_amount_currency", djmoney.models.fields.CurrencyField(choices=[('EUR', 'EUR €'), ('IRT', 'IRT T'), ('USD', 'USD $')], default='IRR', editable=False, max_length=3)),
                ("subtotal_amount", djmoney.models.fields.MoneyField(decimal_places=2, default=decimal.Decimal("0"), default_currency="IRR", max_digits=14)),
                ("discount_amount_currency", djmoney.models.fields.CurrencyField(choices=[('EUR', 'EUR €'), ('IRT', 'IRT T'), ('USD', 'USD $')], default='IRR', editable=False, max_length=3)),
                ("discount_amount", djmoney.models.fields.MoneyField(decimal_places=2, default=decimal.Decimal("0"), default_currency="IRR", max_digits=14)),
                ("tax_amount_currency", djmoney.models.fields.CurrencyField(choices=[('EUR', 'EUR €'), ('IRT', 'IRT T'), ('USD', 'USD $')], default='IRR', editable=False, max_length=3)),
                ("tax_amount", djmoney.models.fields.MoneyField(decimal_places=2, default=decimal.Decimal("0"), default_currency="IRR", max_digits=14)),
                ("total_amount_currency", djmoney.models.fields.CurrencyField(choices=[('EUR', 'EUR €'), ('IRT', 'IRT T'), ('USD', 'USD $')], default='IRR', editable=False, max_length=3)),
                ("total_amount", djmoney.models.fields.MoneyField(decimal_places=2, default=decimal.Decimal("0"), default_currency="IRR", max_digits=14)),
                ("line_items", models.JSONField(default=list)),
                ("customer_name", models.CharField(max_length=180)),
                ("customer_email", models.EmailField(blank=True, max_length=254)),
                ("billing_address", models.TextField(blank=True)),
                ("shipping_address", models.TextField(blank=True)),
                ("status", models.CharField(choices=[("ISSUED", "Issued"), ("VOID", "Void")], default="ISSUED", max_length=8)),
                ("issued_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("voided_at", models.DateTimeField(blank=True, null=True)),
                ("order", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="invoice", to="catalog.order")),
            ],
            options={"ordering": ("-issued_at",)},
        ),
        migrations.CreateModel(
            name="OrderNote",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created", models.DateTimeField(auto_now_add=True, verbose_name="created")),
                ("modified", models.DateTimeField(auto_now=True, verbose_name="modified")),
                ("body", models.TextField(max_length=3000)),
                ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="internal_notes", to="catalog.order")),
                ("author", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="catalog_order_notes", to=django.conf.settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created",)},
        ),
        migrations.AddConstraint(
            model_name="shipment",
            constraint=models.UniqueConstraint(fields=("carrier", "tracking_number"), name="catalog_ship_carrier_track_uq"),
        ),
        migrations.AddIndex(
            model_name="shipment",
            index=models.Index(fields=["order", "status"], name="catalog_ship_ord_st_idx"),
        ),
        migrations.AddConstraint(
            model_name="shipmentevent",
            constraint=models.UniqueConstraint(condition=~models.Q(provider_event_id=""), fields=("shipment", "provider_event_id"), name="catalog_ship_evt_id_uq"),
        ),
        migrations.AddIndex(
            model_name="shipmentevent",
            index=models.Index(fields=["shipment", "occurred_at"], name="catalog_ship_evt_time_idx"),
        ),
        migrations.AddConstraint(
            model_name="refund",
            constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name="catalog_refund_amount_gt_zero"),
        ),
        migrations.AddIndex(
            model_name="refund",
            index=models.Index(fields=["payment", "status"], name="catalog_ref_pay_st_idx"),
        ),
        migrations.AddIndex(
            model_name="ordernote",
            index=models.Index(fields=["order", "created"], name="catalog_note_ord_date_idx"),
        ),
    ]
