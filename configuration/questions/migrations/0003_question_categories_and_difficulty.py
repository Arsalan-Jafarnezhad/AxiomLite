import django.db.models.deletion
from django.db import migrations, models

import accounts.utils.ids


def migrate_expert_difficulty(apps, schema_editor):
    Question = apps.get_model("questions", "Question")
    database = schema_editor.connection.alias
    Question.objects.using(database).filter(difficulty="expert").update(
        difficulty="challenge",
    )


def reverse_challenge_difficulty(apps, schema_editor):
    Question = apps.get_model("questions", "Question")
    database = schema_editor.connection.alias
    Question.objects.using(database).filter(difficulty="challenge").update(
        difficulty="expert",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("questions", "0002_default_python_stdio_evaluator"),
    ]

    operations = [
        migrations.CreateModel(
            name="QuestionCategory",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "public_id",
                    models.CharField(
                        db_index=True,
                        default=accounts.utils.ids.generate_public_id,
                        editable=False,
                        max_length=32,
                        unique=True,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=100, unique=True)),
                (
                    "slug",
                    models.SlugField(
                        allow_unicode=True,
                        blank=True,
                        max_length=120,
                        unique=True,
                    ),
                ),
                ("description", models.TextField(blank=True)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("sort_order", models.PositiveIntegerField(default=0)),
                (
                    "parent",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="children",
                        to="questions.questioncategory",
                    ),
                ),
            ],
            options={
                "verbose_name": "Question category",
                "verbose_name_plural": "Question categories",
                "ordering": ["sort_order", "name"],
                "indexes": [
                    models.Index(
                        fields=["parent", "sort_order"],
                        name="qcat_parent_sort_idx",
                    ),
                    models.Index(
                        fields=["is_active", "sort_order"],
                        name="qcat_active_sort_idx",
                    ),
                ],
            },
        ),
        migrations.AddField(
            model_name="question",
            name="category",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="questions",
                to="questions.questioncategory",
            ),
        ),
        migrations.RunPython(
            migrate_expert_difficulty,
            reverse_challenge_difficulty,
        ),
        migrations.AlterField(
            model_name="question",
            name="difficulty",
            field=models.CharField(
                choices=[
                    ("very_easy", "Very easy"),
                    ("easy", "Easy"),
                    ("medium", "Medium"),
                    ("hard", "Hard"),
                    ("challenge", "Challenge"),
                ],
                db_index=True,
                max_length=10,
            ),
        ),
    ]


