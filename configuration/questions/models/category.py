from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify

from accounts.models.base import BaseModel


class QuestionCategory(BaseModel):
    """Hierarchical category used to organize programming questions."""

    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(
        max_length=120,
        unique=True,
        blank=True,
        allow_unicode=True,
    )
    description = models.TextField(blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
    )
    is_active = models.BooleanField(default=True, db_index=True)
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Question category"
        verbose_name_plural = "Question categories"
        ordering = ["sort_order", "name"]
        indexes = [
            models.Index(
                fields=["parent", "sort_order"],
                name="qcat_parent_sort_idx",
            ),
            models.Index(
                fields=["is_active", "sort_order"],
                name="qcat_active_sort_idx",
            ),
        ]

    def __str__(self):
        return self.full_path

    def clean(self):
        super().clean()
        parent = self.parent
        while parent is not None:
            if self.pk and parent.pk == self.pk:
                raise ValidationError(
                    {"parent": "A category cannot be its own ancestor."}
                )
            parent = parent.parent

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True) or "category"
            candidate = base
            suffix = 1
            queryset = type(self).objects.exclude(pk=self.pk)
            while queryset.filter(slug=candidate).exists():
                suffix += 1
                candidate = f"{base}-{suffix}"
            self.slug = candidate
        super().save(*args, **kwargs)

    @property
    def full_path(self):
        if self.parent_id:
            return f"{self.parent.full_path} > {self.name}"
        return self.name

    def get_descendants(self, include_self=False):
        """Return active descendants ordered by their configured position."""
        descendants = []
        for child in self.children.filter(is_active=True).order_by(
            "sort_order",
            "name",
        ):
            descendants.append(child)
            descendants.extend(child.get_descendants())
        if include_self:
            descendants.insert(0, self)
        return descendants


