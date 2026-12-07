from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from weblog.utils.slug import unique_slug


class Tag(models.Model):
    name = models.CharField(_("Name"), max_length=50, unique=True)
    slug = models.SlugField(_("Slug"), max_length=60, unique=True, blank=True)
    description = models.TextField(_("Description"), blank=True)
    usage_count = models.PositiveIntegerField(
        _("Usage count"), default=0, editable=False, db_index=True
    )
    created_at = models.DateTimeField(_("Created at"), default=timezone.now)
    updated_at = models.DateTimeField(_("Updated at"), auto_now=True)

    class Meta:
        verbose_name = _("Tag")
        verbose_name_plural = _("Tags")
        ordering = ["name"]
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["usage_count"]),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = unique_slug(Tag, self.name, exclude_pk=self.pk)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("weblog:tag", kwargs={"slug": self.slug})

    def get_articles_count(self):
        """Get count of published articles with this tag."""
        from weblog.models import Article

        return Article.objects.published().public().filter(tags=self).count()

    def refresh_usage_count(self):
        """Refresh the cached usage count."""
        self.usage_count = self.get_articles_count()
        self.save(update_fields=["usage_count", "updated_at"])