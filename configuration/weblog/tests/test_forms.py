# weblog/tests/test_forms.py
"""
Tests for weblog forms - validation, cleaning, and edge cases.
"""

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from django.utils import timezone

from weblog.models import Article, Category, Tag, Series, Comment
from weblog.forms.article import ArticleForm
from weblog.forms.comment import CommentForm
from weblog.tests.factories import UserFactory, CategoryFactory, TagFactory, SeriesFactory

User = get_user_model()


class ArticleFormTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.category = CategoryFactory()
        self.tag = TagFactory()
        self.series = SeriesFactory()

    def test_article_form_valid(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "subtitle": "Test subtitle",
                "content": "# Hello\n\nContent here",
                "summary": "Summary",
                "slug": "test-article",
                "category": self.category.pk,
                "tags": [self.tag.pk],
                "series": self.series.pk,
                "status": Article.Status.DRAFT,
                "allow_comments": True,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        form.save_m2m()
        self.assertEqual(article.title, "Test Article")

    def test_article_form_requires_title(self):
        form = ArticleForm(
            data={
                "content": "Content only",
                "status": Article.Status.DRAFT,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)

    def test_article_form_requires_content(self):
        form = ArticleForm(
            data={
                "title": "Title only",
                "status": Article.Status.DRAFT,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("content", form.errors)

    def test_article_form_title_min_length(self):
        form = ArticleForm(
            data={
                "title": "abc",
                "content": "Content",
                "status": Article.Status.DRAFT,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("title", form.errors)

    def test_article_form_slug_field(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "custom-slug",
                "status": Article.Status.DRAFT,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        self.assertEqual(article.slug, "custom-slug")

    def test_article_form_category_relation(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "test-article",
                "category": self.category.pk,
                "status": Article.Status.DRAFT,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        self.assertEqual(article.category, self.category)

    def test_article_form_tags_relation(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "test-article",
                "tags": [self.tag.pk],
                "status": Article.Status.DRAFT,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        form.save_m2m()
        self.assertIn(self.tag, article.tags.all())

    def test_article_form_series_relation(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "test-article",
                "series": self.series.pk,
                "status": Article.Status.DRAFT,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        self.assertEqual(article.series, self.series)

    def test_article_form_status_choices(self):
        for status in [Article.Status.DRAFT, Article.Status.REVIEW, Article.Status.PUBLISHED, Article.Status.ARCHIVED]:
            form = ArticleForm(
                data={
                    "title": "Test Article",
                    "content": "Content",
                    "slug": f"test-{status}",
                    "status": status,
                }
            )
            self.assertTrue(form.is_valid(), f"Status {status} should be valid")

    def test_article_form_visibility_choices(self):
        for visibility in [Article.Visibility.PUBLIC, Article.Visibility.PRIVATE, Article.Visibility.UNLISTED]:
            form = ArticleForm(
                data={
                    "title": "Test Article",
                    "content": "Content",
                    "slug": f"test-{visibility}",
                    "status": Article.Status.DRAFT,
                    "visibility": visibility,
                }
            )
            self.assertTrue(form.is_valid(), f"Visibility {visibility} should be valid")

    def test_article_form_boolean_fields(self):
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "test-article",
                "status": Article.Status.DRAFT,
                "is_featured": True,
                "is_pinned": True,
                "allow_comments": False,
            }
        )
        self.assertTrue(form.is_valid())
        article = form.save(commit=False)
        article.author = self.user
        article.save()
        self.assertTrue(article.is_featured)
        self.assertTrue(article.is_pinned)
        self.assertFalse(article.allow_comments)

    def test_article_form_scheduled_at(self):
        future = timezone.now() + timezone.timedelta(days=1)
        form = ArticleForm(
            data={
                "title": "Test Article",
                "content": "Content",
                "slug": "test-article",
                "status": Article.Status.REVIEW,
                "scheduled_at": future.isoformat(),
            }
        )
        self.assertTrue(form.is_valid())


class CommentFormTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory(allow_comments=True)

    def test_comment_form_valid(self):
        form = CommentForm(
            data={
                "body": "This is a test comment",
            },
            user=self.user,
            article=self.article,
        )
        self.assertTrue(form.is_valid())
        comment = form.save()
        self.assertEqual(comment.body, "This is a test comment")
        self.assertEqual(comment.author, self.user)
        self.assertEqual(comment.article, self.article)

    def test_comment_form_requires_body(self):
        form = CommentForm(
            data={"body": ""},
            user=self.user,
            article=self.article,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)

    def test_comment_form_max_length(self):
        form = CommentForm(
            data={"body": "x" * 2001},
            user=self.user,
            article=self.article,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)

    def test_comment_form_parent_reply(self):
        parent = CommentFactory(article=self.article, author=self.user)
        form = CommentForm(
            data={"body": "Reply"},
            user=self.user,
            article=self.article,
            parent=parent,
        )
        self.assertTrue(form.is_valid())
        comment = form.save()
        self.assertEqual(comment.parent, parent)

    def test_comment_form_strips_whitespace(self):
        form = CommentForm(
            data={"body": "  Whitespace  "},
            user=self.user,
            article=self.article,
        )
        self.assertTrue(form.is_valid())
        comment = form.save()
        self.assertEqual(comment.body, "Whitespace")

    def test_comment_form_user_and_article_set(self):
        form = CommentForm(
            data={"body": "Test"},
            user=self.user,
            article=self.article,
        )
        self.assertTrue(form.is_valid())
        comment = form.save()
        self.assertEqual(comment.author, self.user)
        self.assertEqual(comment.article, self.article)