# weblog/tests/test_serializers.py
"""
Tests for weblog API serializers - fields, nested data, validation.
"""

from django.test import TestCase
from django.contrib.auth import get_user_model

from weblog.api.serializers import (
    ArticleListSerializer,
    ArticleDetailSerializer,
    ArticleImageUploadSerializer,
    CategorySerializer,
    TagSerializer,
    SeriesSerializer,
    CommentSerializer,
    CommentCreateSerializer,
    ReactionSerializer,
    BookmarkSerializer,
)
from weblog.tests.factories import (
    UserFactory,
    ArticleFactory,
    CategoryFactory,
    TagFactory,
    SeriesFactory,
    CommentFactory,
    ReactionFactory,
)

User = get_user_model()


class CategorySerializerTests(TestCase):
    def setUp(self):
        self.category = CategoryFactory(name="Web Dev", slug="web-dev")

    def test_category_serializer_fields(self):
        serializer = CategorySerializer(self.category)
        data = serializer.data
        self.assertEqual(data["id"], self.category.pk)
        self.assertEqual(data["name"], "Web Dev")
        self.assertEqual(data["slug"], "web-dev")

    def test_category_serializer_only_expected_fields(self):
        serializer = CategorySerializer(self.category)
        self.assertEqual(
            set(serializer.data.keys()),
            {"id", "name", "slug"},
        )


class TagSerializerTests(TestCase):
    def setUp(self):
        self.tag = TagFactory(name="Python", slug="python")

    def test_tag_serializer_fields(self):
        serializer = TagSerializer(self.tag)
        data = serializer.data
        self.assertEqual(data["id"], self.tag.pk)
        self.assertEqual(data["name"], "Python")
        self.assertEqual(data["slug"], "python")

    def test_tag_serializer_only_expected_fields(self):
        serializer = TagSerializer(self.tag)
        self.assertEqual(
            set(serializer.data.keys()),
            {"id", "name", "slug"},
        )


class SeriesSerializerTests(TestCase):
    def setUp(self):
        self.series = SeriesFactory(title="Django Series", slug="django-series")

    def test_series_serializer_fields(self):
        serializer = SeriesSerializer(self.series)
        data = serializer.data
        self.assertEqual(data["id"], self.series.pk)
        self.assertEqual(data["title"], "Django Series")
        self.assertEqual(data["slug"], "django-series")


class ArticleListSerializerTests(TestCase):
    def setUp(self):
        self.user = UserFactory(username="author1")
        self.category = CategoryFactory(name="Tech", slug="tech")
        self.article = ArticleFactory(
            author=self.user,
            category=self.category,
            title="List Article",
            slug="list-article",
        )

    def test_article_list_serializer_fields(self):
        serializer = ArticleListSerializer(self.article)
        data = serializer.data
        self.assertEqual(data["id"], self.article.pk)
        self.assertEqual(data["title"], "List Article")
        self.assertEqual(data["slug"], "list-article")
        self.assertEqual(data["author"], "author1")
        self.assertEqual(data["category"]["name"], "Tech")

    def test_article_list_serializer_excludes_content(self):
        serializer = ArticleListSerializer(self.article)
        self.assertNotIn("content", serializer.data)
        self.assertNotIn("tags", serializer.data)

    def test_article_list_serializer_includes_reading_minutes(self):
        serializer = ArticleListSerializer(self.article)
        self.assertIn("reading_minutes", serializer.data)


class ArticleDetailSerializerTests(TestCase):
    def setUp(self):
        self.user = UserFactory(username="detailauthor")
        self.category = CategoryFactory(name="News", slug="news")
        self.tag = TagFactory(name="Django", slug="django")
        self.series = SeriesFactory(title="Series A", slug="series-a")
        self.article = ArticleFactory(
            author=self.user,
            category=self.category,
            series=self.series,
            title="Detail Article",
            slug="detail-article",
        )
        self.article.tags.add(self.tag)

    def test_article_detail_serializer_fields(self):
        serializer = ArticleDetailSerializer(self.article)
        data = serializer.data
        self.assertEqual(data["title"], "Detail Article")
        self.assertEqual(data["author"], "detailauthor")
        self.assertEqual(data["category"]["name"], "News")
        self.assertEqual(data["series"]["title"], "Series A")
        self.assertEqual(len(data["tags"]), 1)
        self.assertEqual(data["tags"][0]["name"], "Django")

    def test_article_detail_serializer_includes_content(self):
        serializer = ArticleDetailSerializer(self.article)
        self.assertIn("content", serializer.data)

    def test_article_detail_serializer_includes_counts(self):
        serializer = ArticleDetailSerializer(self.article)
        self.assertIn("views_count", serializer.data)
        self.assertIn("comments_count", serializer.data)

    def test_article_detail_serializer_read_only(self):
        serializer = ArticleDetailSerializer(self.article)
        # author, category, tags, series are read-only nested
        self.assertTrue(serializer.fields["author"].read_only)
        self.assertTrue(serializer.fields["category"].read_only)
        self.assertTrue(serializer.fields["tags"].read_only)


class ArticleImageUploadSerializerTests(TestCase):
    def test_image_upload_serializer_requires_image(self):
        serializer = ArticleImageUploadSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertIn("image", serializer.errors)

    def test_image_upload_serializer_accepts_image(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        image = SimpleUploadedFile(
            "test.jpg",
            b"file_content",
            content_type="image/jpeg",
        )
        serializer = ArticleImageUploadSerializer(data={"image": image})
        self.assertTrue(serializer.is_valid())


class CommentSerializerTests(TestCase):
    def setUp(self):
        self.user = UserFactory(username="commenter")
        self.article = ArticleFactory()
        self.comment = CommentFactory(
            article=self.article,
            author=self.user,
            body="A test comment",
        )

    def test_comment_serializer_fields(self):
        serializer = CommentSerializer(self.comment)
        data = serializer.data
        self.assertEqual(data["id"], self.comment.pk)
        self.assertEqual(data["body"], "A test comment")
        self.assertEqual(data["author"], "commenter")
        self.assertEqual(data["article"], self.article.pk)
        self.assertEqual(data["status"], self.comment.status)

    def test_comment_serializer_read_only_fields(self):
        serializer = CommentSerializer(self.comment)
        self.assertTrue(serializer.fields["status"].read_only)
        self.assertTrue(serializer.fields["author"].read_only)
        self.assertTrue(serializer.fields["created_at"].read_only)

    def test_comment_serializer_with_parent(self):
        parent = CommentFactory(article=self.article, author=self.user)
        reply = CommentFactory(
            article=self.article,
            author=self.user,
            parent=parent,
        )
        serializer = CommentSerializer(reply)
        self.assertEqual(serializer.data["parent"], parent.pk)


class CommentCreateSerializerTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory()

    def test_comment_create_serializer_valid(self):
        serializer = CommentCreateSerializer(
            data={"article": self.article.pk, "body": "New comment"}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_comment_create_serializer_requires_article(self):
        serializer = CommentCreateSerializer(data={"body": "No article"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("article", serializer.errors)

    def test_comment_create_serializer_requires_body(self):
        serializer = CommentCreateSerializer(
            data={"article": self.article.pk, "body": ""}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("body", serializer.errors)

    def test_comment_create_serializer_with_parent(self):
        parent = CommentFactory(article=self.article, author=self.user)
        serializer = CommentCreateSerializer(
            data={
                "article": self.article.pk,
                "body": "Reply",
                "parent": parent.pk,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            serializer.validated_data["parent"].pk,
            parent.pk,
        )


class ReactionSerializerTests(TestCase):
    def setUp(self):
        self.user = UserFactory()
        self.article = ArticleFactory()
        self.reaction = ReactionFactory(
            article=self.article,
            user=self.user,
            emoji="👍",
        )

    def test_reaction_serializer_fields(self):
        serializer = ReactionSerializer(self.reaction)
        data = serializer.data
        self.assertEqual(data["id"], self.reaction.pk)
        self.assertEqual(data["emoji"], "👍")
        self.assertEqual(data["article"], self.article.pk)
        self.assertEqual(data["user"], self.user.pk)

    def test_reaction_serializer_read_only_user(self):
        serializer = ReactionSerializer(self.reaction)
        self.assertTrue(serializer.fields["user"].read_only)
        self.assertTrue(serializer.fields["created_at"].read_only)


class BookmarkSerializerTests(TestCase):
    def setUp(self):
        from weblog.models import Bookmark
        self.user = UserFactory()
        self.article = ArticleFactory()
        self.bookmark = Bookmark.objects.create(
            article=self.article,
            user=self.user,
        )

    def test_bookmark_serializer_fields(self):
        serializer = BookmarkSerializer(self.bookmark)
        data = serializer.data
        self.assertEqual(data["id"], self.bookmark.pk)
        self.assertEqual(data["article"], self.article.pk)
        self.assertEqual(data["user"], self.user.pk)

    def test_bookmark_serializer_read_only_user(self):
        serializer = BookmarkSerializer(self.bookmark)
        self.assertTrue(serializer.fields["user"].read_only)
        self.assertTrue(serializer.fields["created_at"].read_only)