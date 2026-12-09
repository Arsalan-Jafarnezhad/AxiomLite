"""Add product public IDs and reusable SEO metadata."""

import catalog.utils.public_ids
from django.db import migrations, models


def populate_product_public_ids(apps, schema_editor):
    """Backfill unique compact UUID-v7 identifiers for existing products."""
    database = schema_editor.connection.alias
    Product = apps.get_model("catalog", "Product")
    queryset = Product._base_manager.using(database)
    generated = set()
    batch = []

    for product in queryset.filter(public_id__isnull=True).only("pk").iterator(
        chunk_size=1000
    ):
        public_id = catalog.utils.public_ids.generate_compact_key()
        while public_id in generated:
            public_id = catalog.utils.public_ids.generate_compact_key()
        generated.add(public_id)
        product.public_id = public_id
        batch.append(product)

        if len(batch) >= 1000:
            queryset.bulk_update(batch, ["public_id"], batch_size=1000)
            batch.clear()

    if batch:
        queryset.bulk_update(batch, ["public_id"], batch_size=1000)


class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0008_brand_productattribute_product_sku_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="public_id",
            field=models.CharField(
                blank=True,
                editable=False,
                max_length=32,
                null=True,
            ),
        ),
        migrations.RunPython(
            populate_product_public_ids,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="product",
            name="public_id",
            field=models.CharField(
                default=catalog.utils.public_ids.generate_compact_key,
                editable=False,
                max_length=32,
                unique=True,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="seo_title",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result title. The entity name "
                    "is used when blank."
                ),
                max_length=70,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="seo_description",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result description. The entity "
                    "description is used when blank."
                ),
                max_length=170,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="canonical_url",
            field=models.URLField(
                blank=True,
                help_text=(
                    "Optional absolute canonical URL. The current page URL "
                    "is used when blank."
                ),
                max_length=500,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="seo_index",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to index this page",
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="seo_follow",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to follow links on this page",
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="seo_title",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result title. The entity name "
                    "is used when blank."
                ),
                max_length=70,
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="seo_description",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result description. The entity "
                    "description is used when blank."
                ),
                max_length=170,
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="canonical_url",
            field=models.URLField(
                blank=True,
                help_text=(
                    "Optional absolute canonical URL. The current page URL "
                    "is used when blank."
                ),
                max_length=500,
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="seo_index",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to index this page",
            ),
        ),
        migrations.AddField(
            model_name="category",
            name="seo_follow",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to follow links on this page",
            ),
        ),
        migrations.AddField(
            model_name="brand",
            name="seo_title",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result title. The entity name "
                    "is used when blank."
                ),
                max_length=70,
            ),
        ),
        migrations.AddField(
            model_name="brand",
            name="seo_description",
            field=models.CharField(
                blank=True,
                help_text=(
                    "Optional search-result description. The entity "
                    "description is used when blank."
                ),
                max_length=170,
            ),
        ),
        migrations.AddField(
            model_name="brand",
            name="canonical_url",
            field=models.URLField(
                blank=True,
                help_text=(
                    "Optional absolute canonical URL. The current page URL "
                    "is used when blank."
                ),
                max_length=500,
            ),
        ),
        migrations.AddField(
            model_name="brand",
            name="seo_index",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to index this page",
            ),
        ),
        migrations.AddField(
            model_name="brand",
            name="seo_follow",
            field=models.BooleanField(
                default=True,
                verbose_name="Allow search engines to follow links on this page",
            ),
        ),
    ]
