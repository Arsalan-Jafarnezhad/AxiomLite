"""Remove database-querying defaults from role foreign keys.

Role defaults are now assigned by User.save() at persistence time. Rank
creation always requires an explicit role. This prevents Django's model
checks from querying accounts_role before the table is created.
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_role_and_role_permissions"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.ForeignKey(
                help_text="Controls application-level permissions and account status.",
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="accounts.role",
                verbose_name="Role",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="role",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="ranks",
                to="accounts.role",
                verbose_name="Role",
            ),
        ),
    ]
