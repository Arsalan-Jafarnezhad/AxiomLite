"""Authorization roles and their default-role lookup."""

from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

from .base import BaseModel


def get_default_role_pk() -> int:
    """Return the primary key of the seeded default role.

    The role is created by migration ``0003_role_and_role_permissions``.
    Resolving the model through the app registry keeps this callable safe for
    migration serialization and for custom user-model initialization.
    """
    role_model = apps.get_model("accounts", "Role")
    return role_model.objects.only("pk").get(is_default=True, is_active=True).pk


class Role(BaseModel):
    """A named authorization role assignable to one or more users.

    Roles own application permissions and official-account status. User
    progression is deliberately modeled separately by :class:`Rank`.
    """

    name = models.CharField(_("Name"), max_length=64)
    slug = models.SlugField(_("Slug"), max_length=64, unique=True, blank=True)
    description = models.TextField(_("Description"), max_length=2048, blank=True)
    is_active = models.BooleanField(_("Active"), default=True, db_index=True)
    is_official = models.BooleanField(
        _("Official role"),
        default=False,
        help_text=_("Users with this role are marked as official accounts."),
    )
    is_default = models.BooleanField(
        _("Default role"),
        default=False,
        help_text=_("The role assigned to users who do not specify a role."),
    )
    priority = models.PositiveIntegerField(_("Priority"), default=0)
    permissions = models.ManyToManyField(
        "auth.Permission",
        blank=True,
        related_name="account_roles",
        verbose_name=_("Permissions"),
        help_text=_("Permissions granted to every active user with this role."),
    )

    class Meta:
        verbose_name = _("Role")
        verbose_name_plural = _("Roles")
        ordering = ["-priority", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=("is_default",),
                condition=Q(is_default=True),
                name="accounts_one_default_role",
            ),
            models.CheckConstraint(
                condition=Q(is_default=False) | Q(is_active=True),
                name="accounts_default_role_active",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def clean(self) -> None:
        """Validate role invariants in forms and explicit full_clean calls."""
        super().clean()
        if self.is_default and not self.is_active:
            raise ValidationError({"is_active": _("The default role must remain active.")})

    def save(self, *args, **kwargs) -> None:
        """Normalize the role slug and maintain the single default role."""
        update_fields = kwargs.get("update_fields")
        updates_default = (
            self._state.adding
            or update_fields is None
            or "is_default" in update_fields
        )
        updates_active = (
            self._state.adding
            or update_fields is None
            or "is_active" in update_fields
        )

        if self.is_default and not self.is_active and updates_active:
            raise ValidationError({"is_active": _("The default role must remain active.")})

        if not self.slug:
            self.slug = slugify(self.name.replace("_", " "))
        else:
            self.slug = slugify(self.slug.replace("_", " "))
        if not self.slug:
            raise ValidationError({"slug": _("A role requires a valid slug.")})

        with transaction.atomic():
            if self.is_default and updates_default:
                type(self).objects.filter(is_default=True).exclude(pk=self.pk).update(
                    is_default=False,
                    updated_at=timezone.now(),
                )
            super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Prevent deletion of the role used for new account defaults."""
        if self.is_default:
            raise ValidationError(_("The default role cannot be deleted."))
        return super().delete(*args, **kwargs)

    @property
    def user_count(self) -> int:
        """Return the number of users assigned to this role."""
        return self.users.count()

    @classmethod
    def get_default(cls, using: str | None = None) -> "Role":
        """Return the configured default role from the selected database.

        This lookup is intentionally performed only when a user is saved,
        never as a model-field default. Django instantiates the custom user
        model during system checks and migration planning, before the role
        table necessarily exists.
        """
        queryset = cls._default_manager.all()
        if using is not None:
            queryset = queryset.using(using)
        return queryset.get(is_default=True, is_active=True)
