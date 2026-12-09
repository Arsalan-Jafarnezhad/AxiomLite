"""Reusable SEO metadata fields for public Catalog entities."""

from __future__ import annotations

from django.db import models
from django.utils.html import strip_tags
from django.utils.translation import gettext_lazy as _


class CatalogSEOModel(models.Model):
    """Abstract SEO metadata shared by products, categories, and brands."""

    seo_title = models.CharField(
        max_length=70,
        blank=True,
        help_text=_(
            "Optional search-result title. The entity name is used when blank."
        ),
    )
    seo_description = models.CharField(
        max_length=170,
        blank=True,
        help_text=_(
            "Optional search-result description. The entity "
            "description is used when blank."
        ),
    )
    canonical_url = models.URLField(
        max_length=500,
        blank=True,
        help_text=_(
            "Optional absolute canonical URL. The current page URL is used when blank."
        ),
    )
    seo_index = models.BooleanField(
        default=True,
        verbose_name=_("Allow search engines to index this page"),
    )
    seo_follow = models.BooleanField(
        default=True,
        verbose_name=_("Allow search engines to follow links on this page"),
    )

    class Meta:
        abstract = True

    @property
    def meta_title(self) -> str:
        """Return the configured SEO title or the entity name."""
        return (self.seo_title or self.name).strip()

    @property
    def meta_description(self) -> str:
        """Return a plain-text, length-limited description for metadata."""
        value = self.seo_description or getattr(self, "description", "")
        return " ".join(strip_tags(str(value)).split())[:170]

    @property
    def meta_robots(self) -> str:
        """Build the robots directive from the two independent SEO switches."""
        index = "index" if self.seo_index else "noindex"
        follow = "follow" if self.seo_follow else "nofollow"
        return f"{index},{follow}"

