from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("catalog", "0004_alter_product_price"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SavedAddress",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(help_text="For example: Home or Office.", max_length=60)),
                ("recipient_name", models.CharField(max_length=120)),
                ("phone_number", models.CharField(max_length=30)),
                ("city", models.CharField(max_length=100)),
                ("province", models.CharField(blank=True, max_length=100)),
                ("postal_code", models.CharField(blank=True, max_length=30)),
                ("address", models.TextField(max_length=2000)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("modified_at", models.DateTimeField(auto_now=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="saved_addresses", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "verbose_name": "Saved address",
                "verbose_name_plural": "Saved addresses",
                "ordering": ("-is_default", "-modified_at", "label"),
            },
        ),
        migrations.AddConstraint(
            model_name="savedaddress",
            constraint=models.UniqueConstraint(
                condition=Q(is_default=True),
                fields=("user",),
                name="catalog_one_default_saved_address",
            ),
        ),
    ]

