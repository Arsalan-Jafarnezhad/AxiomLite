# Add unique checkout idempotency tokens without changing existing orders.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalog", "0002_ecommerce_checkout")]

    operations = [
        migrations.AddField(
            model_name="order",
            name="checkout_token",
            field=models.CharField(
                blank=True,
                null=True,
                unique=True,
                editable=False,
                help_text="One-time checkout idempotency token; not a payment credential.",
                max_length=64,
            ),
        ),
    ]
