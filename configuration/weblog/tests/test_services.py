# weblog/tests/test_services.py
"""
Tests for weblog services - reactions, search, SEO, comments.
"""

from django.test import TestCase
from django.contrib.auth import get_user_model

from weblog.models import Article, Comment, Reaction, ArticleSEO
from weblog.services.reactions import (
    reaction_summary,
    toggle_reaction,
    user_reactions,
    ALLOWED_EMOJIS,
)
from weblog.services.search import (
    autocomplete,
    search_articles,
    similar_articles,
    advanced_search,
    popular_articles,
    latest_articles,
)
from weblog.services.seo import (
    generate_meta_description,
    generate_meta_title,
    update_seo,
    get_canonical_url,
    get_open_graph_data,
    get_twitter_card_data,
)
from weblog.services.comments import (
    approve_comment,
    reject_comment,
    mark_comment_pending,
    delete_comment,
    restore_comment,
)
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    CommentFactory,
)

User = get_user_model()


class ReactionServiceTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory()

    def test_toggle_reaction_create(self):
        created, reaction = toggle_reaction(
            article=self.article, user=self.user, emoji="👍"
        )
        self.assertTrue(created)
        self.assertEqual(reaction.emoji, "👍")
        self.assertEqual(reaction.article, self.article)
        self.assertEqual(reaction.user, self.user)

    def test_toggle_reaction_remove(self):
        toggle_reaction(article=self.article, user=self.user, emoji="👍")
        removed, value = toggle_reaction(
            article=self.article, user=self.user, emoji="👍"
        )
        self.assertTrue(removed)
        self.assertIsNone(value)
        self.assertFalse(
            Reaction.objects.filter(
                article=self.article, user=self.user, emoji="👍"
            ).exists()
        )

    def test_toggle_reaction_invalid_emoji(self):
        with self.assertRaises(ValueError):
            toggle_reaction(article=self.article, user=self.user, emoji="invalid")

    def test_toggle_reaction_all_allowed_emojis(self):
        for emoji in ALLOWED_EMOJIS:
            user = UserFactory()
            created, reaction = toggle_reaction(
                article=self.article, user=user, emoji=emoji
            )
            self.assertTrue(created, f"Emoji {emoji} should be allowed")

    def test_reaction_summary(self):
        user2 = UserFactory()
        user3 = UserFactory()
        toggle_reaction(article=self.article, user=self.user, emoji="👍")
        toggle_reaction(article=self.article, user=user2, emoji="👍")
        toggle_reaction(article=self.article, user=user3, emoji="❤️")
        summary = reaction_summary(self.article)
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]["emoji"], "👍")
        self.assertEqual(summary[0]["count"], 2)

    def test_user_reactions(self):
        toggle_reaction(article=self.article, user=self.user, emoji="👍")
        toggle_reaction(article=self.article, user=self.user, emoji="❤️")
        reactions = user_reactions(self.article, self.user)
        self.assertEqual(reactions, {"👍", "❤️"})

    def test_user_reactions_empty(self):
        reactions = user_reactions(self.article, self.user)
        self.assertEqual(reactions, set())

    def test_user_reactions_anonymous(self):
        from django.contrib.auth.models import AnonymousUser
        reactions = user_reactions(self.article, AnonymousUser())
        self.assertEqual(reactions, set())


class SearchServiceTests(TestCase):
    def setUp(self):
        self.category = CategoryFactory()
        self.tag = TagFactory()
        self.article1 = ArticleFactory(
            title="Django Testing Guide",
            content="Learn how to test Django applications",
            category=self.category,
            status=Article.Status.PUBLISHED,
        )
        self.article1.tags.add(self.tag)
        self.article2 = ArticleFactory(
            title="React Testing",
            content="Testing React components",
            status=Article.Status.PUBLISHED,
        )
        self.article3 = ArticleFactory(
            title="Draft Article",
            content="This is a draft",
            status=Article.Status.DRAFT,
        )

    def test_search_articles_by_title(self):
        results = search_articles("Django")
        self.assertIn(self.article1, results)
        self.assertNotIn(self.article2, results)

    def test_search_articles_empty_query(self):
        results = search_articles("")
        self.assertEqual(results.count(), 0)

    def test_search_articles_only_published(self):
        results = search_articles("Article")
        self.assertNotIn(self.article3, results)

    def test_autocomplete(self):
        suggestions = autocomplete("Djan", limit=5)
        self.assertIn(self.article1.title, suggestions)

    def test_autocomplete_empty(self):
        suggestions = autocomplete("")
        self.assertEqual(suggestions, [])

    def test_autocomplete_limit(self):
        ArticleFactory.create_batch(
            10, title="Test Article", status=Article.Status.PUBLISHED
        )
        suggestions = autocomplete("Test", limit=3)
        self.assertEqual(len(suggestions), 3)

    def test_similar_articles(self):
        similar = ArticleFactory(
            category=self.category, status=Article.Status.PUBLISHED
        )
        results = similar_articles(self.article1)
        self.assertIn(similar, results)
        self.assertNotIn(self.article1, results)

    def test_similar_articles_limit(self):
        ArticleFactory.create_batch(
            10, category=self.category, status=Article.Status.PUBLISHED
        )
        results = similar_articles(self.article1, limit=3)
        self.assertEqual(len(results), 3)

    def test_advanced_search_by_category(self):
        results = advanced_search(category=self.category.slug)
        self.assertIn(self.article1, results)
        self.assertNotIn(self.article2, results)

    def test_advanced_search_by_tag(self):
        results = advanced_search(tag=self.tag.slug)
        self.assertIn(self.article1, results)

    def test_advanced_search_by_featured(self):
        featured = ArticleFactory(is_featured=True, status=Article.Status.PUBLISHED)
        results = advanced_search(featured=True)
        self.assertIn(featured, results)

    def test_popular_articles(self):
        results = popular_articles(limit=5)
        self.assertIsInstance(results, list)

    def test_latest_articles(self):
        results = latest_articles(limit=5)
        self.assertLessEqual(len(results), 5)


class SEOServiceTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory(
            title="Test Article Title",
            summary="Test article summary for SEO",
        )

    def test_generate_meta_title(self):
        title = generate_meta_title(self.article)
        self.assertEqual(title, "Test Article Title")

    def test_generate_meta_title_truncates(self):
        self.article.title = "A" * 100
        self.article.save()
        title = generate_meta_title(self.article)
        self.assertLessEqual(len(title), 60)
        self.assertTrue(title.endswith("..."))

    def test_generate_meta_description(self):
        desc = generate_meta_description(self.article)
        self.assertEqual(desc, "Test article summary for SEO")

    def test_generate_meta_description_truncates(self):
        self.article.summary = "A" * 200
        self.article.save()
        desc = generate_meta_description(self.article)
        self.assertLessEqual(len(desc), 160)
        self.assertTrue(desc.endswith("..."))

    def test_generate_meta_description_from_content(self):
        self.article.summary = ""
        self.article.content = "Content for description"
        self.article.save()
        desc = generate_meta_description(self.article)
        self.assertEqual(desc, "Content for description")

    def test_update_seo_creates(self):
        seo = update_seo(self.article, meta_title="SEO Title")
        self.assertEqual(seo.meta_title, "SEO Title")
        self.assertTrue(ArticleSEO.objects.filter(article=self.article).exists())

    def test_update_seo_updates_existing(self):
        ArticleSEO.objects.create(article=self.article, meta_title="Old Title")
        seo = update_seo(self.article, meta_title="New Title")
        self.assertEqual(seo.meta_title, "New Title")

    def test_update_seo_all_fields(self):
        seo = update_seo(
            self.article,
            meta_title="Title",
            meta_description="Description",
            canonical_url="https://example.com/custom/",
        )
        self.assertEqual(seo.meta_title, "Title")
        self.assertEqual(seo.meta_description, "Description")
        self.assertEqual(seo.canonical_url, "https://example.com/custom/")

    def test_get_canonical_url_default(self):
        url = get_canonical_url(self.article)
        self.assertIn(self.article.slug, url)

    def test_get_open_graph_data(self):
        data = get_open_graph_data(self.article)
        self.assertEqual(data["type"], "article")
        self.assertIn("title", data)
        self.assertIn("description", data)
        self.assertIn("url", data)

    def test_get_twitter_card_data(self):
        data = get_twitter_card_data(self.article)
        self.assertIn("card", data)
        self.assertEqual(data["card"], "summary")


class CommentServiceTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory()

    def test_approve_comment(self):
        comment = CommentFactory(
            article=self.article, status=Comment.Status.PENDING
        )
        approved = approve_comment(comment)
        self.assertEqual(approved.status, Comment.Status.APPROVED)

    def test_reject_comment(self):
        comment = CommentFactory(
            article=self.article, status=Comment.Status.PENDING
        )
        rejected = reject_comment(comment)
        self.assertEqual(rejected.status, Comment.Status.REJECTED)

    def test_mark_comment_pending(self):
        comment = CommentFactory(
            article=self.article, status=Comment.Status.APPROVED
        )
        pending = mark_comment_pending(comment)
        self.assertEqual(pending.status, Comment.Status.PENDING)

    def test_delete_comment_soft(self):
        comment = CommentFactory(article=self.article)
        deleted = delete_comment(comment)
        self.assertIsNotNone(deleted.deleted_at)

    def test_restore_comment(self):
        comment = CommentFactory(article=self.article)
        delete_comment(comment)
        restored = restore_comment(comment)
        self.assertIsNone(restored.deleted_at)