"""Role-specific progression ranks."""

from django.core.validators import MinLengthValidator, MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from accounts.utils.upload_paths import rank_image_upload_path

from .base import BaseModel


class Rank(BaseModel):
    """A progression milestone available to users with a particular role.

    ``activation_level`` is the minimum profile level required to receive the
    rank. If multiple ranks match, the highest activation level wins, followed
    by priority.
    """

    role = models.ForeignKey(
        "accounts.Role",
        on_delete=models.PROTECT,
        related_name="ranks",
        verbose_name=_("Role"),
    )
    name = models.CharField(
        _("Name"),
        max_length=64,
        validators=[MinLengthValidator(2)],
    )
    description = models.TextField(_("Description"), max_length=2048, blank=True)
    activation_level = models.PositiveIntegerField(
        _("Activation level"),
        validators=[MinValueValidator(0)],
    )
    priority = models.PositiveIntegerField(
        _("Priority"),
        default=0,
        validators=[MinValueValidator(0)],
    )
    image = models.ImageField(_("Image"), upload_to=rank_image_upload_path, blank=True)

    class Meta:
        verbose_name = _("Rank")
        verbose_name_plural = _("Ranks")
        ordering = ["role__priority", "-priority", "activation_level", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=("role", "priority"),
                name="unique_rank_priority_per_role",
            ),
            models.UniqueConstraint(
                Lower("name"),
                "role",
                name="unique_rank_name_per_role_ci",
            ),
        ]
        indexes = [
            models.Index(
                fields=("role", "activation_level"),
                name="accounts_rank_role_level_idx",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.role.name}: {self.name}"

    @classmethod
    def for_user(cls, user):
        """Return the highest rank currently unlocked by ``user``."""
        profile = getattr(user, "profile", None)
        role_id = getattr(user, "role_id", None)
        if profile is None or role_id is None:
            return None

        return (
            cls.objects.filter(
                role_id=role_id,
                activation_level__lte=profile.level,
            )
            .order_by("-activation_level", "-priority", "name")
            .first()
        )
