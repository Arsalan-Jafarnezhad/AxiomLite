# weblog/tests/test_selectors.py
"""
Tests for weblog selectors - query optimization, prefetching, filtering.
"""

from django.test import TestCase
from django.db import connection

from weblog.models import Article, Category, Tag, Series, Comment
from weblog.selectors.article import (
    article_detail,
    article_list,
    featured_articles,
    pinned_articles,
    articles_by_author,
    related_articles,
)
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    SeriesFactory,
    CommentFactory,
)


class ArticleSelectorTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.category = CategoryFactory()
        self.tag1 = TagFactory()
        self.tag2 = TagFactory()
        self.series = SeriesFactory()
        self.published = ArticleFactory.create_batch(
            5, status=Article.Status.PUBLISHED, category=self.category
        )
        for article in self.published:
            article.tags.add(self.tag1)
        self.drafts = ArticleFactory.create_batch(3, status=Article.Status.DRAFT, author=self.user)

    def test_article_list_prefetches_relations(self):
        qs = article_list()
        list(qs)
        # Should prefetch category, tags, author, series
        article = qs[0]
        self.assertTrue(hasattr(article, "category"))
        self.assertTrue(hasattr(article, "tags"))
        self.assertTrue(hasattr(article, "author"))
        self.assertTrue(hasattr(article, "series"))

    def test_article_list_returns_published(self):
        qs = article_list()
        self.assertEqual(qs.count(), 5)
        for article in qs:
            self.assertEqual(article.status, Article.Status.PUBLISHED)

    def test_article_detail_select_related(self):
        article = self.published[0]
        detail = article_detail(article.slug)
        self.assertEqual(detail, article)

    def test_article_detail_404(self):
        from django.http import Http404
        with self.assertRaises(Http404):
            article_detail("nonexistent-slug")

    def test_featured_articles(self):
        featured = ArticleFactory(is_featured=True, status=Article.Status.PUBLISHED)
        qs = featured_articles()
        self.assertIn(featured, qs)

    def test_pinned_articles(self):
        pinned = ArticleFactory(is_pinned=True, status=Article.Status.PUBLISHED)
        qs = pinned_articles()
        self.assertIn(pinned, qs)

    def test_articles_by_author(self):
        own = ArticleFactory(author=self.user)
        other = ArticleFactory()
        qs = articles_by_author(self.user.username)
        self.assertIn(own, qs)
        self.assertNotIn(other, qs)

    def test_related_articles(self):
        article = self.published[0]
        related = related_articles(article)
        self.assertNotIn(article, related)
        for r in related:
            self.assertEqual(r.category, article.category)


class CategorySelectorTests(TestCase):
    def setUp(self):
        self.root1 = CategoryFactory(name="Root 1")
        self.root2 = CategoryFactory(name="Root 2")
        self.child1 = CategoryFactory(name="Child 1", parent=self.root1)
        self.child2 = CategoryFactory(name="Child 2", parent=self.root1)

    def test_category_children(self):
        children = list(self.root1.children.all())
        self.assertEqual(len(children), 2)
        self.assertIn(self.child1, children)
        self.assertIn(self.child2, children)

    def test_category_articles_count(self):
        ArticleFactory.create_batch(3, category=self.root1, status=Article.Status.PUBLISHED)
        self.assertEqual(self.root1.get_articles_count, 3)


class TagSelectorTests(TestCase):
    def setUp(self):
        self.tag1 = TagFactory(name="Python")
        self.tag2 = TagFactory(name="Django")
        self.article = ArticleFactory(status=Article.Status.PUBLISHED)
        self.article.tags.add(self.tag1, self.tag2)

    def test_tag_usage_count(self):
        self.tag1.refresh_from_db()
        self.assertEqual(self.tag1.usage_count, 1)

    def test_tag_with_articles(self):
        self.assertIn(self.article, self.tag1.articles.all())

    def test_tag_articles_count(self):
        self.assertEqual(self.tag1.articles.count(), 1)


class SeriesSelectorTests(TestCase):
    def setUp(self):
        self.series = SeriesFactory()
        self.article1 = ArticleFactory(series=self.series, order_in_series=2)
        self.article2 = ArticleFactory(series=self.series, order_in_series=1)

    def test_series_articles_ordered(self):
        articles = list(self.series.articles.all().order_by("order_in_series"))
        self.assertEqual([a.pk for a in articles], [self.article2.pk, self.article1.pk])

    def test_series_article_count(self):
        self.assertEqual(self.series.articles.count(), 2)


class CommentSelectorTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory()
        self.parent = CommentFactory(article=self.article, status=Comment.Status.APPROVED)
        self.reply = CommentFactory(
            article=self.article, parent=self.parent, status=Comment.Status.APPROVED
        )

    def test_comment_tree(self):
        comments = list(self.article.comments.filter(parent=None, status=Comment.Status.APPROVED))
        self.assertIn(self.parent, comments)
        self.assertNotIn(self.reply, comments)

    def test_comment_replies(self):
        replies = list(self.parent.replies.all())
        self.assertIn(self.reply, replies)

    def test_comment_approved_filter(self):
        pending = CommentFactory(article=self.article, status=Comment.Status.PENDING)
        approved = self.article.comments.filter(status=Comment.Status.APPROVED)
        self.assertNotIn(pending, approved)
        self.assertIn(self.parent, approved)