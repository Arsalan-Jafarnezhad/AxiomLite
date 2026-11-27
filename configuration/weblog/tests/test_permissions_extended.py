# weblog/tests/test_permissions_extended.py
"""
Extended permission tests for weblog - object-level permissions,
API permissions, and edge cases.
"""

from django.test import TestCase
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from rest_framework.test import APIRequestFactory

from weblog.permissions import (
    is_article_owner,
    require_article_owner,
    is_comment_owner,
    require_comment_owner,
    user_can_edit_article,
)
from weblog.models import Article, Comment
from weblog.tests.factories import UserFactory, ArticleFactory, CommentFactory

User = get_user_model()


class ArticlePermissionFunctionTests(TestCase):
    def setUp(self):
        self.owner = UserFactory()
        self.other = UserFactory()
        self.staff = UserFactory(is_staff=True)
        self.superuser = UserFactory(is_superuser=True)
        self.article = ArticleFactory(author=self.owner)

    def test_is_article_owner_true(self):
        self.assertTrue(is_article_owner(self.owner, self.article))

    def test_is_article_owner_false(self):
        self.assertFalse(is_article_owner(self.other, self.article))

    def test_is_article_owner_staff(self):
        self.assertTrue(is_article_owner(self.staff, self.article))

    def test_is_article_owner_superuser(self):
        self.assertTrue(is_article_owner(self.superuser, self.article))

    def test_is_article_owner_anonymous(self):
        self.assertFalse(is_article_owner(AnonymousUser(), self.article))

    def test_is_article_owner_none_user(self):
        self.assertFalse(is_article_owner(None, self.article))

    def test_is_article_owner_none_article(self):
        self.assertFalse(is_article_owner(self.owner, None))

    def test_require_article_owner_allows_owner(self):
        result = require_article_owner(self.owner, self.article)
        self.assertTrue(result)

    def test_require_article_owner_allows_staff(self):
        result = require_article_owner(self.staff, self.article)
        self.assertTrue(result)

    def test_require_article_owner_raises_for_other(self):
        from django.core.exceptions import PermissionDenied
        with self.assertRaises(PermissionDenied):
            require_article_owner(self.other, self.article)

    def test_require_article_owner_raises_for_anonymous(self):
        from django.core.exceptions import PermissionDenied
        with self.assertRaises(PermissionDenied):
            require_article_owner(AnonymousUser(), self.article)


class CommentPermissionFunctionTests(TestCase):
    def setUp(self):
        self.owner = UserFactory()
        self.other = UserFactory()
        self.staff = UserFactory(is_staff=True)
        self.comment = CommentFactory(author=self.owner)

    def test_is_comment_owner_true(self):
        self.assertTrue(is_comment_owner(self.owner, self.comment))

    def test_is_comment_owner_false(self):
        self.assertFalse(is_comment_owner(self.other, self.comment))

    def test_is_comment_owner_staff(self):
        self.assertTrue(is_comment_owner(self.staff, self.comment))

    def test_require_comment_owner_allows_owner(self):
        result = require_comment_owner(self.owner, self.comment)
        self.assertTrue(result)

    def test_require_comment_owner_raises_for_other(self):
        from django.core.exceptions import PermissionDenied
        with self.assertRaises(PermissionDenied):
            require_comment_owner(self.other, self.comment)


class UserCanEditArticleTests(TestCase):
    def setUp(self):
        self.owner = UserFactory()
        self.other = UserFactory()
        self.staff = UserFactory(is_staff=True)
        self.article = ArticleFactory(author=self.owner)

    def test_owner_can_edit(self):
        self.assertTrue(user_can_edit_article(self.owner, self.article))

    def test_other_cannot_edit(self):
        self.assertFalse(user_can_edit_article(self.other, self.article))

    def test_staff_can_edit(self):
        self.assertTrue(user_can_edit_article(self.staff, self.article))

    def test_draft_owner_can_edit(self):
        self.article.status = Article.Status.DRAFT
        self.article.save()
        self.assertTrue(user_can_edit_article(self.owner, self.article))

    def test_published_owner_can_edit(self):
        self.article.status = Article.Status.PUBLISHED
        self.article.save()
        self.assertTrue(user_can_edit_article(self.owner, self.article))

    def test_deleted_article_cannot_edit(self):
        self.article.delete()
        self.assertFalse(user_can_edit_article(self.owner, self.article))


class DeletedUserPermissionTests(TestCase):
    def test_deleted_user_article_permission(self):
        user = UserFactory()
        article = ArticleFactory(author=user)
        user.delete()
        self.assertFalse(is_article_owner(user, article))

    def test_deleted_user_comment_permission(self):
        user = UserFactory()
        comment = CommentFactory(author=user)
        user.delete()
        self.assertFalse(is_comment_owner(user, comment))