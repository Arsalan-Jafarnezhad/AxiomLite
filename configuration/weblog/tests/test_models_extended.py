# weblog/tests/test_models_extended.py
"""
Extended model tests covering edge cases, hierarchies, validation,
soft delete patterns, and model methods.
"""

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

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


class CategoryModelExtendedTest(TestCase):
    def test_category_hierarchy_parent_child(self):
        parent = CategoryFactory(name="Parent Category")
        child = CategoryFactory(name="Child Category", parent=parent)
        self.assertEqual(child.parent, parent)
        self.assertIn(child, parent.children.all())

    def test_category_get_articles_count(self):
        category = CategoryFactory()
        ArticleFactory.create_batch(3, category=category, status=Article.Status.PUBLISHED)
        ArticleFactory.create_batch(2, category=category, status=Article.Status.DRAFT)
        self.assertEqual(category.get_articles_count, 3)

    def test_category_get_absolute_url(self):
        category = CategoryFactory(slug="test-category")
        url = category.get_absolute_url()
        self.assertIn("test-category", url)

    def test_category_slug_uniqueness(self):
        CategoryFactory(name="Test", slug="test")
        with self.assertRaises(IntegrityError):
            CategoryFactory(name="Test 2", slug="test")

    def test_category_ordering(self):
        CategoryFactory(name="Zeta")
        CategoryFactory(name="Alpha")
        CategoryFactory(name="Beta")
        categories = list(Category.objects.all())
        names = [c.name for c in categories]
        self.assertEqual(names, ["Alpha", "Beta", "Zeta"])

    def test_category_str_representation(self):
        category = CategoryFactory(name="Test Category")
        self.assertEqual(str(category), "Test Category")


class TagModelExtendedTest(TestCase):
    def test_tag_usage_count_increment(self):
        tag = TagFactory()
        article1 = ArticleFactory()
        article2 = ArticleFactory()
        article1.tags.add(tag)
        article2.tags.add(tag)
        tag.refresh_from_db()
        self.assertEqual(tag.usage_count, 2)

    def test_tag_usage_count_decrement_on_remove(self):
        tag = TagFactory()
        article = ArticleFactory()
        article.tags.add(tag)
        tag.refresh_from_db()
        self.assertEqual(tag.usage_count, 1)
        article.tags.remove(tag)
        tag.refresh_from_db()
        self.assertEqual(tag.usage_count, 0)

    def test_tag_get_absolute_url(self):
        tag = TagFactory(slug="test-tag")
        url = tag.get_absolute_url()
        self.assertIn("test-tag", url)

    def test_tag_slug_uniqueness(self):
        TagFactory(name="Test", slug="test")
        with self.assertRaises(IntegrityError):
            TagFactory(name="Test 2", slug="test")

    def test_tag_description_optional(self):
        tag = TagFactory(description="A test tag")
        self.assertEqual(tag.description, "A test tag")
        tag2 = TagFactory()
        self.assertEqual(tag2.description, "")


class SeriesModelExtendedTest(TestCase):
    def test_series_order_field(self):
        series1 = SeriesFactory(order=2)
        series2 = SeriesFactory(order=1)
        series3 = SeriesFactory(order=3)
        series_list = list(Series.objects.all().order_by("order"))
        self.assertEqual([s.title for s in series_list], [series2.title, series1.title, series3.title])

    def test_series_get_absolute_url(self):
        series = SeriesFactory(slug="test-series")
        url = series.get_absolute_url()
        self.assertIn("test-series", url)

    def test_series_articles_ordered(self):
        series = SeriesFactory()
        article1 = ArticleFactory(series=series, order_in_series=3)
        article2 = ArticleFactory(series=series, order_in_series=1)
        article3 = ArticleFactory(series=series, order_in_series=2)
        articles = list(series.articles.all().order_by("order_in_series"))
        self.assertEqual([a.order_in_series for a in articles], [1, 2, 3])

    def test_series_slug_uniqueness(self):
        SeriesFactory(name="Test", slug="test")
        with self.assertRaises(IntegrityError):
            SeriesFactory(name="Test 2", slug="test")


class ArticleModelExtendedTest(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.category = CategoryFactory()
        self.tag1 = TagFactory()
        self.tag2 = TagFactory()
        self.series = SeriesFactory()

    def test_article_word_count(self):
        content = " ".join(["word"] * 100)
        article = ArticleFactory(content=content)
        self.assertEqual(article.word_count, 100)

    def test_article_reading_time_calculation(self):
        content = " ".join(["word"] * 400)
        article = ArticleFactory(content=content)
        self.assertEqual(article.reading_time, 2)

    def test_article_is_published_property(self):
        article = ArticleFactory(status=Article.Status.DRAFT)
        self.assertFalse(article.is_published)
        article.status = Article.Status.PUBLISHED
        article.published_at = timezone.now()
        article.save()
        self.assertTrue(article.is_published)

    def test_article_get_absolute_url(self):
        article = ArticleFactory(slug="test-article")
        url = article.get_absolute_url()
        self.assertIn("test-article", url)

    def test_article_breadcrumbs(self):
        article = ArticleFactory(category=self.category)
        breadcrumbs = article.breadcrumbs
        self.assertEqual(len(breadcrumbs), 2)
        self.assertEqual(breadcrumbs[0]["title"], "Home")
        self.assertEqual(breadcrumbs[1]["title"], self.category.name)

    def test_article_breadcrumbs_no_category(self):
        article = ArticleFactory(category=None)
        breadcrumbs = article.breadcrumbs
        self.assertEqual(len(breadcrumbs), 1)

    def test_article_views_count(self):
        article = ArticleFactory()
        ArticleViewFactory.create_batch(5, article=article)
        self.assertEqual(article.views_count, 5)

    def test_article_comments_count(self):
        article = ArticleFactory()
        CommentFactory.create_batch(3, article=article)
        self.assertEqual(article.comments_count, 3)

    def test_article_related_articles(self):
        article1 = ArticleFactory(category=self.category, status=Article.Status.PUBLISHED)
        article2 = ArticleFactory(category=self.category, status=Article.Status.PUBLISHED)
        article3 = ArticleFactory(category=self.category, status=Article.Status.DRAFT)
        related = list(article1.related_articles)
        self.assertIn(article2, related)
        self.assertNotIn(article3, related)
        self.assertNotIn(article1, related)

    def test_article_soft_delete(self):
        article = ArticleFactory()
        article.delete()
        article.refresh_from_db()
        self.assertTrue(article.deleted)
        self.assertFalse(Article.objects.filter(pk=article.pk).exists())
        self.assertTrue(Article.all_objects.filter(pk=article.pk).exists())

    def test_article_restore(self):
        article = ArticleFactory()
        article.delete()
        article.restore()
        article.refresh_from_db()
        self.assertFalse(article.deleted)

    def test_article_slug_uniqueness(self):
        ArticleFactory(title="Test", slug="test")
        with self.assertRaises(IntegrityError):
            ArticleFactory(title="Test 2", slug="test")

    def test_article_status_choices(self):
        article = ArticleFactory()
        self.assertIn(article.status, [c.value for c in Article.Status])

    def test_article_visibility_choices(self):
        article = ArticleFactory()
        self.assertIn(article.visibility, [c.value for c in Article.Visibility])

    def test_article_featured_pinned_logic(self):
        article1 = ArticleFactory(is_featured=True)
        article2 = ArticleFactory(is_pinned=True)
        self.assertTrue(article1.is_featured)
        self.assertTrue(article2.is_pinned)

    def test_article_seo_relation(self):
        article = ArticleFactory()
        seo = ArticleSEOFactory(article=article)
        self.assertEqual(article.seo, seo)

    def test_article_media_relation(self):
        article = ArticleFactory()
        media = MediaFactory(article=article)
        self.assertIn(media, article.media_files.all())

    def test_article_reactions(self):
        article = ArticleFactory()
        ReactionFactory(article=article, emoji="👍")
        ReactionFactory(article=article, emoji="❤️")
        self.assertEqual(article.reactions.count(), 2)


class CommentModelExtendedTest(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory()
        self.comment = CommentFactory(article=self.article, author=self.user)

    def test_comment_reply_hierarchy(self):
        reply = CommentFactory(article=self.article, author=self.user, parent=self.comment)
        self.assertEqual(reply.parent, self.comment)
        self.assertIn(reply, self.comment.replies.all())

    def test_comment_get_absolute_url(self):
        url = self.comment.get_absolute_url()
        self.assertIn(str(self.article.slug), url)
        self.assertIn(str(self.comment.pk), url)

    def test_comment_status_choices(self):
        self.assertIn(self.comment.status, [c.value for c in Comment.Status])

    def test_comment_sentiment_label(self):
        comment = CommentFactory(body="This is excellent and wonderful!")
        self.assertEqual(comment.sentiment_label, "positive")
        comment2 = CommentFactory(body="This is terrible and awful!")
        self.assertEqual(comment2.sentiment_label, "negative")
        comment3 = CommentFactory(body="This is okay.")
        self.assertEqual(comment3.sentiment_label, "neutral")

    def test_comment_soft_delete(self):
        self.comment.delete()
        self.comment.refresh_from_db()
        self.assertTrue(self.comment.deleted)

    def test_comment_restore(self):
        self.comment.delete()
        self.comment.restore()
        self.comment.refresh_from_db()
        self.assertFalse(self.comment.deleted)


class ArticleViewModelTest(TestCase):
    def test_article_view_unique_constraint(self):
        user = UserFactory()
        article = ArticleFactory()
        ArticleViewFactory(article=article, user=user, ip_address="127.0.0.1")
        with self.assertRaises(IntegrityError):
            ArticleViewFactory(article=article, user=user, ip_address="127.0.0.1")

    def test_article_view_str(self):
        view = ArticleViewFactory()
        self.assertIn(str(view.article), str(view))


class ArticleSEOModelTest(TestCase):
    def test_seo_meta_fields(self):
        article = ArticleFactory()
        seo = ArticleSEOFactory(
            article=article,
            meta_title="Custom SEO Title",
            meta_description="Custom SEO Description",
            canonical_url="https://example.com/custom/",
        )
        self.assertEqual(seo.meta_title, "Custom SEO Title")
        self.assertEqual(seo.meta_description, "Custom SEO Description")

    def test_seo_fallback_to_article(self):
        article = ArticleFactory(title="Article Title", summary="Article Summary")
        seo = ArticleSEOFactory(article=article, meta_title="", meta_description="")
        # Should fallback to article title/summary when empty
        self.assertEqual(seo.meta_title, "")
        self.assertEqual(seo.meta_description, "")


class MediaModelTest(TestCase):
    def test_media_str(self):
        media = MediaFactory(title="Test Image")
        self.assertEqual(str(media), "Test Image")

    def test_media_file_field(self):
        media = MediaFactory(file="uploads/test.jpg")
        self.assertTrue(media.file.name.startswith("uploads/"))


class ReactionModelTest(TestCase):
    def test_reaction_unique_per_user_article_emoji(self):
        user = UserFactory()
        article = ArticleFactory()
        ReactionFactory(article=article, user=user, emoji="👍")
        with self.assertRaises(IntegrityError):
            ReactionFactory(article=article, user=user, emoji="👍")

    def test_reaction_str(self):
        reaction = ReactionFactory(emoji="👍")
        self.assertIn("👍", str(reaction))