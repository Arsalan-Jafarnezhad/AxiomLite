from django.db import migrations, models


def set_default_python_evaluator(apps, schema_editor):
    Question = apps.get_model("questions", "Question")
    database = schema_editor.connection.alias
    Question.objects.using(database).filter(
        evaluator="manual",
    ).exclude(
        evaluation_type="manual",
    ).update(
        evaluator="python_stdio",
    )


class Migration(migrations.Migration):
    dependencies = [
        ("questions", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            set_default_python_evaluator,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="question",
            name="evaluator",
            field=models.CharField(default="python_stdio", max_length=80),
        ),
    ]
