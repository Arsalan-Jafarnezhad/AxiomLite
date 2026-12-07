# weblog/tests/test_views_extended.py
"""
Extended view tests covering pagination, filtering, context data,
and edge cases for public and dashboard views.
"""

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.utils import timezone

from weblog.models import Article, Category, Tag, Series, Comment
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    SeriesFactory,
    CommentFactory,
)

User = get_user_model()


class ArticleListViewExtendedTests(TestCase):
    def setUp(self):
        self.category = CategoryFactory()
        self.tag = TagFactory()
        self.series = SeriesFactory()
        self.published_articles = ArticleFactory.create_batch(
            15, status=Article.Status.PUBLISHED, category=self.category
        )
        for article in self.published_articles:
            article.tags.add(self.tag)

    def test_article_list_pagination(self):
        response = self.client.get(reverse("weblog:articles"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(len(response.context["articles"]), 10)

    def test_article_list_page_2(self):
        response = self.client.get(reverse("weblog:articles") + "?page=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["articles"]), 5)

    def test_article_list_custom_page_size(self):
        response = self.client.get(reverse("weblog:articles") + "?page_size=5")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["articles"]), 5)

    def test_article_list_page_size_capped(self):
        response = self.client.get(reverse("weblog:articles") + "?page_size=100")
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.context["articles"]), 50)

    def test_article_list_context_total(self):
        response = self.client.get(reverse("weblog:articles"))
        self.assertEqual(response.context["total_articles"], 15)


class ArticleDetailViewExtendedTests(TestCase):
    def setUp(self):
        self.article = ArticleFactory(
            status=Article.Status.PUBLISHED,
            content="# Hello\n\nWorld",
        )

    def test_article_detail_increments_view_count(self):
        initial_views = self.article.views_count
        self.client.get(self.article.get_absolute_url())
        self.article.refresh_from_db()
        self.assertEqual(self.article.views_count, initial_views + 1)

    def test_article_detail_context(self):
        response = self.client.get(self.article.get_absolute_url())
        self.assertIn("article", response.context)
        self.assertIn("related_articles", response.context)
        self.assertIn("comments", response.context)
        self.assertIn("sentiment_summary", response.context)
        self.assertIn("reaction_summary", response.context)
        self.assertIn("comment_form", response.context)

    def test_article_detail_draft_not_accessible(self):
        draft = ArticleFactory(status=Article.Status.DRAFT)
        response = self.client.get(draft.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_article_detail_related_excludes_self(self):
        other = ArticleFactory(
            category=self.article.category, status=Article.Status.PUBLISHED
        )
        response = self.client.get(self.article.get_absolute_url())
        related = response.context["related_articles"]
        self.assertNotIn(self.article, related)

    def test_article_detail_renders_markdown(self):
        response = self.client.get(self.article.get_absolute_url())
        self.assertContains(response, "<h1>Hello</h1>")

    def test_article_detail_previous_next(self):
        older = ArticleFactory(
            status=Article.Status.PUBLISHED,
            published_at=timezone.now() - timezone.timedelta(days=1),
        )
        newer = ArticleFactory(
            status=Article.Status.PUBLISHED,
            published_at=timezone.now() + timezone.timedelta(days=1),
        )
        response = self.client.get(self.article.get_absolute_url())
        self.assertEqual(response.context["previous_article"], older)
        self.assertEqual(response.context["next_article"], newer)


class CategoryViewExtendedTests(TestCase):
    def setUp(self):
        self.category = CategoryFactory()
        self.child_category = CategoryFactory(parent=self.category)
        self.article1 = ArticleFactory(
            category=self.category, status=Article.Status.PUBLISHED
        )
        self.article2 = ArticleFactory(
            category=self.child_category, status=Article.Status.PUBLISHED
        )

    def test_category_page_shows_articles(self):
        response = self.client.get(
            reverse("weblog:category", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.article1.title)

    def test_category_page_context(self):
        response = self.client.get(
            reverse("weblog:category", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(response.context["category"], self.category)

    def test_category_page_not_found(self):
        response = self.client.get(
            reverse("weblog:category", kwargs={"slug": "nonexistent"})
        )
        self.assertEqual(response.status_code, 404)


class TagViewExtendedTests(TestCase):
    def setUp(self):
        self.tag = TagFactory()
        self.article = ArticleFactory(status=Article.Status.PUBLISHED)
        self.article.tags.add(self.tag)

    def test_tag_page_shows_articles(self):
        response = self.client.get(
            reverse("weblog:tag", kwargs={"slug": self.tag.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.article.title)

    def test_tag_page_context(self):
        response = self.client.get(
            reverse("weblog:tag", kwargs={"slug": self.tag.slug})
        )
        self.assertEqual(response.context["tag"], self.tag)

    def test_tag_page_not_found(self):
        response = self.client.get(
            reverse("weblog:tag", kwargs={"slug": "nonexistent"})
        )
        self.assertEqual(response.status_code, 404)


class SeriesViewExtendedTests(TestCase):
    def setUp(self):
        self.series = SeriesFactory()
        self.article1 = ArticleFactory(
            series=self.series, order_in_series=2, status=Article.Status.PUBLISHED
        )
        self.article2 = ArticleFactory(
            series=self.series, order_in_series=1, status=Article.Status.PUBLISHED
        )

    def test_series_page_shows_articles(self):
        response = self.client.get(
            reverse("weblog:series", kwargs={"slug": self.series.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.article1.title)

    def test_series_page_context(self):
        response = self.client.get(
            reverse("weblog:series", kwargs={"slug": self.series.slug})
        )
        self.assertEqual(response.context["series"], self.series)


class AuthorViewExtendedTests(TestCase):
    def setUp(self):
        self.author = UserFactory()
        self.article1 = ArticleFactory(
            author=self.author, status=Article.Status.PUBLISHED
        )
        self.article2 = ArticleFactory(
            author=self.author, status=Article.Status.PUBLISHED
        )

    def test_author_page_shows_articles(self):
        response = self.client.get(
            reverse("weblog:author", kwargs={"username": self.author.username})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.article1.title)

    def test_author_page_context(self):
        response = self.client.get(
            reverse("weblog:author", kwargs={"username": self.author.username})
        )
        self.assertEqual(response.context["author"], self.author)

    def test_author_page_not_found(self):
        response = self.client.get(
            reverse("weblog:author", kwargs={"username": "nonexistent"})
        )
        self.assertEqual(response.status_code, 404)


class ArchiveViewExtendedTests(TestCase):
    def test_archive_page(self):
        ArticleFactory()
        response = self.client.get(reverse("weblog:archive"))
        self.assertEqual(response.status_code, 200)

    def test_archive_context_title(self):
        response = self.client.get(reverse("weblog:archive"))
        self.assertEqual(response.context["archive_title"], "Archive")


class SearchViewExtendedTests(TestCase):
    def setUp(self):
        self.article1 = ArticleFactory(
            title="Django Testing Guide",
            content="Learn Django testing",
            status=Article.Status.PUBLISHED,
        )
        self.article2 = ArticleFactory(
            title="React Testing",
            content="React testing library",
            status=Article.Status.PUBLISHED,
        )

    def test_search_by_title(self):
        response = self.client.get(reverse("weblog:search"), {"q": "Django"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Django Testing Guide")

    def test_search_by_content(self):
        response = self.client.get(reverse("weblog:search"), {"q": "React"})
        self.assertContains(response, "React Testing")

    def test_search_empty_query(self):
        response = self.client.get(reverse("weblog:search"), {"q": ""})
        self.assertEqual(response.status_code, 200)

    def test_search_context_query(self):
        response = self.client.get(reverse("weblog:search"), {"q": "Django"})
        self.assertEqual(response.context["query"], "Django")

    def test_search_context_filters(self):
        response = self.client.get(reverse("weblog:search"), {"q": "test"})
        self.assertIn("filters", response.context)

    def test_search_with_category_filter(self):
        category = CategoryFactory()
        ArticleFactory(category=category, status=Article.Status.PUBLISHED)
        response = self.client.get(
            reverse("weblog:search"),
            {"q": "", "category": category.slug},
        )
        self.assertEqual(response.status_code, 200)


class CommentViewExtendedTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory(
            status=Article.Status.PUBLISHED, allow_comments=True
        )
        self.client.login(username=self.user.username, password="password123")

    def test_create_comment_success(self):
        response = self.client.post(
            reverse("weblog:comment-create"),
            {"article": self.article.pk, "body": "Test comment"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Comment.objects.filter(body="Test comment").exists())

    def test_create_comment_on_disabled_article(self):
        self.article.allow_comments = False
        self.article.save()
        response = self.client.post(
            reverse("weblog:comment-create"),
            {"article": self.article.pk, "body": "Test comment"},
        )
        # Redirects with error message, not 403
        self.assertEqual(response.status_code, 302)

    def test_create_comment_requires_login(self):
        self.client.logout()
        response = self.client.post(
            reverse("weblog:comment-create"),
            {"article": self.article.pk, "body": "Test"},
        )
        self.assertEqual(response.status_code, 302)

    def test_comment_approve_requires_owner(self):
        other_user = UserFactory()
        comment = CommentFactory(
            article=self.article, author=other_user, status=Comment.Status.PENDING
        )
        response = self.client.post(
            reverse("weblog:comment-approve", kwargs={"pk": comment.pk})
        )
        self.assertEqual(response.status_code, 404)

    def test_comment_approve_by_article_author(self):
        comment = CommentFactory(
            article=self.article, author=UserFactory(), status=Comment.Status.PENDING
        )
        response = self.client.post(
            reverse("weblog:comment-approve", kwargs={"pk": comment.pk})
        )
        self.assertEqual(response.status_code, 200)
        comment.refresh_from_db()
        self.assertEqual(comment.status, Comment.Status.APPROVED)


class DashboardViewExtendedTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.client.login(username=self.user.username, password="password123")

    def test_dashboard_requires_authentication(self):
        self.client.logout()
        response = self.client.get(reverse("weblog:dashboard:index"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_access(self):
        response = self.client.get(reverse("weblog:dashboard:index"))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_context(self):
        ArticleFactory.create_batch(3, author=self.user)
        response = self.client.get(reverse("weblog:dashboard:index"))
        self.assertIn("total_articles", response.context)
        self.assertIn("latest_articles", response.context)

    def test_dashboard_article_list(self):
        own = ArticleFactory(author=self.user)
        response = self.client.get(reverse("weblog:dashboard:articles"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, own.title)

    def test_dashboard_create_article(self):
        response = self.client.post(
            reverse("weblog:dashboard:article-create"),
            {
                "title": "New Article",
                "content": "Content here",
                "summary": "Summary",
                "slug": "new-article",
                "status": Article.Status.DRAFT,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Article.objects.filter(title="New Article").exists())

    def test_dashboard_update_own_article(self):
        article = ArticleFactory(author=self.user, title="Original")
        response = self.client.post(
            reverse("weblog:dashboard:article-update", kwargs={"pk": article.pk}),
            {
                "title": "Updated Title",
                "content": "Updated content",
                "slug": article.slug,
                "status": Article.Status.PUBLISHED,
            },
        )
        self.assertEqual(response.status_code, 302)
        article.refresh_from_db()
        self.assertEqual(article.title, "Updated Title")

    def test_dashboard_update_other_article_forbidden(self):
        other_article = ArticleFactory()
        response = self.client.get(
            reverse("weblog:dashboard:article-update", kwargs={"pk": other_article.pk})
        )
        self.assertEqual(response.status_code, 403)

    def test_dashboard_delete_own_article(self):
        article = ArticleFactory(author=self.user)
        response = self.client.post(
            reverse("weblog:dashboard:article-delete", kwargs={"pk": article.pk})
        )
        self.assertEqual(response.status_code, 302)

    def test_dashboard_comment_list(self):
        article = ArticleFactory(author=self.user)
        CommentFactory(article=article)
        response = self.client.get(reverse("weblog:dashboard:comments"))
        self.assertEqual(response.status_code, 200)


class IndexViewExtendedTests(TestCase):
    def test_index_page(self):
        response = self.client.get(reverse("weblog:index"))
        self.assertEqual(response.status_code, 200)

    def test_index_context(self):
        ArticleFactory.create_batch(3, status=Article.Status.PUBLISHED)
        response = self.client.get(reverse("weblog:index"))
        self.assertIn("featured_articles", response.context)
        self.assertIn("pinned_articles", response.context)
        self.assertIn("latest_articles", response.context)
        self.assertIn("categories", response.context)
        self.assertIn("total_articles", response.context)