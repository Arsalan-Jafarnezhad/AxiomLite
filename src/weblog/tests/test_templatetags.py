# weblog/tests/test_templatetags.py
"""
Tests for weblog template tags and filters.
"""

from django.test import TestCase
from django.template import Context, Template

from weblog.templatetags.weblog_tags import (
    article_reading_time,
    article_views,
    article_comments,
    latest_article_list,
    featured_article_list,
    render_article_markdown,
    truncate_content,
    reading_time_label,
    percentage,
)
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    CommentFactory,
)


class ArticleReadingTimeTagTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory(
            content=" ".join(["word"] * 400)
        )

    def test_article_reading_time_returns_minutes(self):
        result = article_reading_time(self.article)
        self.assertEqual(result, self.article.reading_minutes)
        self.assertGreater(result, 0)

    def test_article_reading_time_via_template(self):
        template = Template(
            "{% load weblog_tags %}{% article_reading_time article %}"
        )
        rendered = template.render(Context({"article": self.article}))
        self.assertTrue(rendered.strip().isdigit())


class ArticleViewsTagTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory()

    def test_article_views_returns_count(self):
        result = article_views(self.article)
        self.assertEqual(result, self.article.views_count)

    def test_article_views_via_template(self):
        template = Template(
            "{% load weblog_tags %}{% article_views article %}"
        )
        rendered = template.render(Context({"article": self.article}))
        self.assertEqual(rendered.strip(), str(self.article.views_count))


class ArticleCommentsTagTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory()
        CommentFactory(article=self.article)

    def test_article_comments_returns_count(self):
        result = article_comments(self.article)
        self.assertEqual(result, self.article.comments_count)

    def test_article_comments_via_template(self):
        template = Template(
            "{% load weblog_tags %}{% article_comments article %}"
        )
        rendered = template.render(Context({"article": self.article}))
        self.assertEqual(rendered.strip(), str(self.article.comments_count))


class LatestArticleListTagTests(TestCase):
    def setUp(self):
        ArticleFactory.create_batch(3, status=ArticleFactory.Status.PUBLISHED)

    def test_latest_article_list_returns_queryset(self):
        result = latest_article_list(limit=2)
        self.assertEqual(len(result), 2)

    def test_latest_article_list_default_limit(self):
        result = latest_article_list()
        self.assertLessEqual(len(result), 5)


class FeaturedArticleListTagTests(TestCase):
    def setUp(self):
        self.featured = ArticleFactory(is_featured=True, status=Article.Status.PUBLISHED)
        ArticleFactory(is_featured=False, status=Article.Status.PUBLISHED)

    def test_featured_article_list_returns_featured(self):
        result = featured_article_list(limit=5)
        self.assertIn(self.featured, result)
        for article in result:
            self.assertTrue(article.is_featured)


class RenderArticleMarkdownFilterTests(TestCase):
    def test_render_markdown_heading(self):
        result = render_article_markdown("# Hello")
        self.assertIn("<h1>Hello</h1>", result)

    def test_render_markdown_bold(self):
        result = render_article_markdown("**Bold**")
        self.assertIn("<strong>Bold</strong>", result)

    def test_render_markdown_empty(self):
        result = render_article_markdown("")
        self.assertEqual(result, "")

    def test_render_markdown_none(self):
        result = render_article_markdown(None)
        self.assertEqual(result, "")

    def test_render_markdown_via_template(self):
        template = Template(
            "{% load weblog_tags %}{{ content|render_article_markdown }}"
        )
        rendered = template.render(Context({"content": "## Subheading"}))
        self.assertIn("<h2>Subheading</h2>", rendered)


class TruncateContentFilterTests(TestCase):
    def test_truncate_short_content(self):
        result = truncate_content("Short", length=150)
        self.assertEqual(result, "Short")

    def test_truncate_long_content(self):
        result = truncate_content("A" * 200, length=150)
        self.assertEqual(len(result), 153)
        self.assertTrue(result.endswith("..."))

    def test_truncate_empty(self):
        result = truncate_content("")
        self.assertEqual(result, "")

    def test_truncate_none(self):
        result = truncate_content(None)
        self.assertEqual(result, "")

    def test_truncate_via_template(self):
        template = Template(
            "{% load weblog_tags %}{{ content|truncate_content:10 }}"
        )
        rendered = template.render(Context({"content": "A" * 20}))
        self.assertTrue(rendered.endswith("..."))


class ReadingTimeLabelFilterTests(TestCase):
    def test_reading_time_label_one_minute(self):
        result = reading_time_label(1)
        self.assertEqual(result, "1 min read")

    def test_reading_time_label_zero(self):
        result = reading_time_label(0)
        self.assertEqual(result, "1 min read")

    def test_reading_time_label_multiple(self):
        result = reading_time_label(5)
        self.assertEqual(result, "5 mins read")

    def test_reading_time_label_via_template(self):
        template = Template(
            "{% load weblog_tags %}{{ minutes|reading_time_label }}"
        )
        rendered = template.render(Context({"minutes": 3}))
        self.assertEqual(rendered, "3 mins read")


class PercentageFilterTests(TestCase):
    def test_percentage_normal(self):
        result = percentage(50, 200)
        self.assertEqual(result, 25.0)

    def test_percentage_zero_total(self):
        result = percentage(50, 0)
        self.assertEqual(result, 0)

    def test_percentage_full(self):
        result = percentage(100, 100)
        self.assertEqual(result, 100.0)

    def test_percentage_rounding(self):
        result = percentage(1, 3)
        self.assertEqual(result, 33.33)

    def test_percentage_via_template(self):
        template = Template(
            "{% load weblog_tags %}{{ value|percentage:total }}"
        )
        rendered = template.render(Context({"value": 25, "total": 100}))
        self.assertEqual(rendered, "25.0")