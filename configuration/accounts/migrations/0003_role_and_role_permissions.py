# Generated for the role-based accounts authorization model.

import accounts.models.role
import accounts.utils.ids
import accounts.utils.upload_paths
import django.core.validators
import django.db.models.deletion
import django.db.models.functions.text
from django.db import migrations, models
from django.db.models import Q


def create_roles_and_assign_existing_records(apps, schema_editor):
    """Seed standard roles and migrate legacy official groups safely.

    Existing Django groups are intentionally retained. Founder/Owner group
    members become owners and Manager group members become admins. Everyone
    else receives the default Member role. Existing ranks are assigned to
    Member because the old rank model was global rather than role-scoped.
    """
    database = schema_editor.connection.alias
    Role = apps.get_model("accounts", "Role")
    User = apps.get_model("accounts", "User")
    Rank = apps.get_model("accounts", "Rank")

    role_definitions = (
        {
            "name": "Owner",
            "slug": "owner",
            "description": "Platform owner role; configure its permissions explicitly.",
            "is_official": True,
            "is_default": False,
            "priority": 100,
        },
        {
            "name": "Admin",
            "slug": "admin",
            "description": "Platform administration role; configure its permissions explicitly.",
            "is_official": True,
            "is_default": False,
            "priority": 80,
        },
        {
            "name": "Moderator",
            "slug": "moderator",
            "description": "Community moderation role.",
            "is_official": True,
            "is_default": False,
            "priority": 50,
        },
        {
            "name": "Member",
            "slug": "member",
            "description": "Default role for registered users.",
            "is_official": False,
            "is_default": True,
            "priority": 0,
        },
    )

    roles = {}
    for definition in role_definitions:
        role, _ = Role._base_manager.using(database).get_or_create(
            slug=definition["slug"],
            defaults=definition,
        )
        roles[role.slug] = role

    owner_group_users = User._base_manager.using(database).filter(
        groups__name__in=("Founder", "Owner"),
    ).distinct()
    owner_group_users.update(role_id=roles["owner"].pk)
    User._base_manager.using(database).filter(is_superuser=True).update(
        role_id=roles["owner"].pk,
    )

    manager_group_users = (
        User._base_manager.using(database)
        .filter(groups__name="Manager")
        .exclude(role_id=roles["owner"].pk)
        .distinct()
    )
    manager_group_users.update(role_id=roles["admin"].pk)
    User._base_manager.using(database).filter(is_staff=True).exclude(
        role_id=roles["owner"].pk,
    ).update(role_id=roles["admin"].pk)

    User._base_manager.using(database).filter(role__isnull=True).update(
        role_id=roles["member"].pk,
    )
    Rank._base_manager.using(database).filter(role__isnull=True).update(
        role_id=roles["member"].pk,
    )


def noop_reverse(apps, schema_editor):
    """Role assignment is intentionally not reversed destructively."""


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_alter_user_managers"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        migrations.CreateModel(
            name="Role",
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
                ("name", models.CharField(max_length=64, verbose_name="Name")),
                (
                    "slug",
                    models.SlugField(blank=True, max_length=64, unique=True, verbose_name="Slug"),
                ),
                (
                    "description",
                    models.TextField(blank=True, max_length=2048, verbose_name="Description"),
                ),
                (
                    "is_active",
                    models.BooleanField(db_index=True, default=True, verbose_name="Active"),
                ),
                (
                    "is_official",
                    models.BooleanField(
                        default=False,
                        help_text="Users with this role are marked as official accounts.",
                        verbose_name="Official role",
                    ),
                ),
                (
                    "is_default",
                    models.BooleanField(
                        default=False,
                        help_text="The role assigned to users who do not specify a role.",
                        verbose_name="Default role",
                    ),
                ),
                ("priority", models.PositiveIntegerField(default=0, verbose_name="Priority")),
                (
                    "permissions",
                    models.ManyToManyField(
                        blank=True,
                        related_name="account_roles",
                        to="auth.permission",
                        verbose_name="Permissions",
                        help_text="Permissions granted to every active user with this role.",
                    ),
                ),
            ],
            options={
                "verbose_name": "Role",
                "verbose_name_plural": "Roles",
                "ordering": ["-priority", "name"],
                "constraints": [
                    models.UniqueConstraint(
                        condition=Q(("is_default", True)),
                        fields=("is_default",),
                        name="accounts_one_default_role",
                    ),
                    models.CheckConstraint(
                        condition=Q(("is_default", False)) | Q(("is_active", True)),
                        name="accounts_default_role_active",
                    ),
                ],
            },
        ),
        migrations.AddField(
            model_name="user",
            name="role",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="accounts.role",
                verbose_name="Role",
            ),
        ),
        migrations.AddField(
            model_name="rank",
            name="role",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="ranks",
                to="accounts.role",
                verbose_name="Role",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="name",
            field=models.CharField(
                max_length=64,
                validators=[django.core.validators.MinLengthValidator(2)],
                verbose_name="Name",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="description",
            field=models.TextField(
                blank=True,
                max_length=2048,
                verbose_name="Description",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="activation_level",
            field=models.PositiveIntegerField(
                validators=[django.core.validators.MinValueValidator(0)],
                verbose_name="Activation level",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="priority",
            field=models.PositiveIntegerField(
                default=0,
                validators=[django.core.validators.MinValueValidator(0)],
                verbose_name="Priority",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="image",
            field=models.ImageField(
                blank=True,
                upload_to=accounts.utils.upload_paths.rank_image_upload_path,
                verbose_name="Image",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="rank",
            name="unique_rank_priority",
        ),
        migrations.RunPython(
            create_roles_and_assign_existing_records,
            noop_reverse,
        ),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.ForeignKey(
                default=accounts.models.role.get_default_role_pk,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="users",
                to="accounts.role",
                verbose_name="Role",
                help_text="Controls application-level permissions and account status.",
            ),
        ),
        migrations.AlterField(
            model_name="rank",
            name="role",
            field=models.ForeignKey(
                default=accounts.models.role.get_default_role_pk,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="ranks",
                to="accounts.role",
                verbose_name="Role",
            ),
        ),
        migrations.AlterModelOptions(
            name="rank",
            options={
                "verbose_name": "Rank",
                "verbose_name_plural": "Ranks",
                "ordering": ["role__priority", "-priority", "activation_level", "name"],
            },
        ),
        migrations.AddConstraint(
            model_name="rank",
            constraint=models.UniqueConstraint(
                fields=("role", "priority"),
                name="unique_rank_priority_per_role",
            ),
        ),
        migrations.AddConstraint(
            model_name="rank",
            constraint=models.UniqueConstraint(
                django.db.models.functions.text.Lower("name"),
                "role",
                name="unique_rank_name_per_role_ci",
            ),
        ),
        migrations.AddIndex(
            model_name="rank",
            index=models.Index(
                fields=["role", "activation_level"],
                name="accounts_rank_role_level_idx",
            ),
        ),
    ]
