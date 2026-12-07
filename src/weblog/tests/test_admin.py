# weblog/tests/test_admin.py
"""
Tests for weblog admin - configuration, list display, filters, search,
readonly fields, prepopulated fields, and custom actions.

These tests focus on admin class configuration (fast, no HTTP) plus
a few HTTP smoke tests for the changelist.
"""

from django.conf import settings
from django.test import TestCase, override_settings
from django.urls import reverse
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model

from weblog.models import (
    Article,
    Category,
    Tag,
    Series,
    Comment,
    ArticleView,
    ArticleSEO,
    Media,
    Reaction,
)
from weblog.admin.article import ArticleAdmin
from weblog.admin.category import CategoryAdmin
from weblog.admin.tag import TagAdmin
from weblog.admin.series import SeriesAdmin
from weblog.admin.comment import CommentAdmin
from weblog.admin.view import ArticleViewAdmin
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    SeriesFactory,
    CommentFactory,
    ArticleViewFactory,
    ArticleSEOFactory,
    MediaFactory,
    ReactionFactory,
)

User = get_user_model()


class ArticleAdminConfigTests(TestCase):
    """Configuration-only tests for ArticleAdmin (no HTTP)."""

    def setUp(self):
        self.admin = ArticleAdmin(Article, AdminSite())

    def test_prepopulated_slug(self):
        self.assertEqual(self.admin.prepopulated_fields["slug"], ("title",))

    def test_readonly_fields(self):
        self.assertIn("reading_minutes", self.admin.readonly_fields)
        self.assertIn("created_at", self.admin.readonly_fields)
        self.assertIn("updated_at", self.admin.readonly_fields)

    def test_list_display_config(self):
        self.assertIn("title", self.admin.list_display)
        self.assertIn("author", self.admin.list_display)
        self.assertIn("status", self.admin.list_display)
        self.assertIn("category", self.admin.list_display)
        self.assertIn("reading_minutes", self.admin.list_display)

    def test_list_filter_config(self):
        self.assertIn("status", self.admin.list_filter)
        self.assertIn("visibility", self.admin.list_filter)
        self.assertIn("category", self.admin.list_filter)
        self.assertIn("is_featured", self.admin.list_filter)
        self.assertIn("is_pinned", self.admin.list_filter)

    def test_search_fields(self):
        self.assertIn("title", self.admin.search_fields)
        self.assertIn("author__username", self.admin.search_fields)
        self.assertIn("content", self.admin.search_fields)

    def test_fieldsets_present(self):
        self.assertTrue(len(self.admin.fieldsets) > 0)
        titles = [fs[0] for fs in self.admin.fieldsets]
        self.assertIn("Main Information", titles)
        self.assertIn("Publishing", titles)

    def test_inlines_present(self):
        self.assertGreaterEqual(len(self.admin.inlines), 2)

    def test_list_per_page(self):
        self.assertEqual(self.admin.list_per_page, 30)

    def test_autocomplete_fields(self):
        self.assertIn("author", self.admin.autocomplete_fields)
        self.assertIn("category", self.admin.autocomplete_fields)
        self.assertIn("tags", self.admin.autocomplete_fields)


class CategoryAdminConfigTests(TestCase):
    def setUp(self):
        self.admin = CategoryAdmin(Category, AdminSite())

    def test_prepopulated_slug(self):
        self.assertEqual(self.admin.prepopulated_fields["slug"], ("name",))

    def test_readonly_fields(self):
        self.assertIn("slug", self.admin.readonly_fields)
        self.assertIn("created_at", self.admin.readonly_fields)

    def test_list_display(self):
        self.assertIn("name", self.admin.list_display)
        self.assertIn("slug", self.admin.list_display)

    def test_search_fields(self):
        self.assertIn("name", self.admin.search_fields)


class TagAdminConfigTests(TestCase):
    def setUp(self):
        self.admin = TagAdmin(Tag, AdminSite())

    def test_prepopulated_slug(self):
        self.assertEqual(self.admin.prepopulated_fields["slug"], ("name",))

    def test_list_display(self):
        self.assertIn("name", self.admin.list_display)
        self.assertIn("slug", self.admin.list_display)


class SeriesAdminConfigTests(TestCase):
    def setUp(self):
        self.admin = SeriesAdmin(Series, AdminSite())

    def test_prepopulated_slug(self):
        self.assertEqual(self.admin.prepopulated_fields["slug"], ("title",))

    def test_list_display(self):
        self.assertIn("title", self.admin.list_display)

    def test_search_fields(self):
        self.assertIn("title", self.admin.search_fields)
        self.assertIn("description", self.admin.search_fields)


class CommentAdminConfigTests(TestCase):
    def setUp(self):
        self.admin = CommentAdmin(Comment, AdminSite())

    def test_list_display_config(self):
        self.assertIn("article", self.admin.list_display)
        self.assertIn("author", self.admin.list_display)
        self.assertIn("status", self.admin.list_display)
        self.assertIn("sentiment_label", self.admin.list_display)

    def test_list_filter_config(self):
        self.assertIn("status", self.admin.list_filter)
        self.assertIn("sentiment_label", self.admin.list_filter)

    def test_search_fields(self):
        self.assertIn("body", self.admin.search_fields)
        self.assertIn("author__username", self.admin.search_fields)

    def test_readonly_fields(self):
        self.assertIn("created_at", self.admin.readonly_fields)
        self.assertIn("sentiment_score", self.admin.readonly_fields)
        self.assertIn("sentiment_label", self.admin.readonly_fields)

    def test_actions_config(self):
        self.assertIn("approve_comments", self.admin.actions)
        self.assertIn("reject_comments", self.admin.actions)

    def test_approve_action_updates_status(self):
        comment = CommentFactory(status=Comment.Status.PENDING)
        self.admin.approve_comments(None, Comment.objects.filter(pk=comment.pk))
        comment.refresh_from_db()
        self.assertEqual(comment.status, Comment.Status.APPROVED)

    def test_reject_action_updates_status(self):
        comment = CommentFactory(status=Comment.Status.APPROVED)
        self.admin.reject_comments(None, Comment.objects.filter(pk=comment.pk))
        comment.refresh_from_db()
        self.assertEqual(comment.status, Comment.Status.REJECTED)


class ArticleViewAdminConfigTests(TestCase):
    def setUp(self):
        self.admin = ArticleViewAdmin(ArticleView, AdminSite())

    def test_readonly_fields(self):
        self.assertIn("created_at", self.admin.readonly_fields)

    def test_list_display(self):
        self.assertIn("article", self.admin.list_display)
        self.assertIn("user", self.admin.list_display)
        self.assertIn("ip_address", self.admin.list_display)


@override_settings(
    STORAGES={
        "default": {
            "BACKEND": settings.STORAGES["default"]["BACKEND"],
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class AdminHttpSmokeTests(TestCase):
    """Minimal HTTP smoke tests for admin changelist pages."""

    def setUp(self):
        self.superuser = UserFactory(is_superuser=True, is_staff=True)
        self.client.force_login(self.superuser)

    def test_article_changelist_ok(self):
        response = self.client.get(reverse("admin:weblog_article_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_category_changelist_ok(self):
        response = self.client.get(reverse("admin:weblog_category_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_tag_changelist_ok(self):
        response = self.client.get(reverse("admin:weblog_tag_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_series_changelist_ok(self):
        response = self.client.get(reverse("admin:weblog_series_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_comment_changelist_ok(self):
        response = self.client.get(reverse("admin:weblog_comment_changelist"))
        self.assertEqual(response.status_code, 200)

    def test_regular_user_redirected(self):
        regular = UserFactory()
        self.client.force_login(regular)
        response = self.client.get(reverse("admin:weblog_article_changelist"))
        self.assertEqual(response.status_code, 302)