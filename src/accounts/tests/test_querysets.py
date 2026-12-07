"""Tests for accounts querysets."""

import pytest

from accounts.models import Role, User


@pytest.fixture
def users(db):
    """Create a representative set of users."""
    return {
        "active": User.objects.create_user(
            "active@example.com",
            "password123",
            is_active=True,
        ),
        "inactive": User.objects.create_user(
            "inactive@example.com",
            "password123",
            is_active=False,
        ),
        "verified": User.objects.create_user(
            "verified@example.com",
            "password123",
            is_verified=True,
        ),
        "unverified": User.objects.create_user(
            "unverified@example.com",
            "password123",
            is_verified=False,
        ),
    }


@pytest.mark.django_db
class TestUserQuerySet:
    """Test collection-level user operations."""

    def test_active(self, users):
        queryset = User.objects.active()

        assert users["active"] in queryset
        assert users["inactive"] not in queryset

    def test_inactive(self, users):
        queryset = User.objects.inactive()

        assert users["inactive"] in queryset
        assert users["active"] not in queryset

    def test_verified(self, users):
        queryset = User.objects.verified()

        assert users["verified"] in queryset
        assert users["unverified"] not in queryset

    def test_unverified(self, users):
        queryset = User.objects.unverified()

        assert users["unverified"] in queryset
        assert users["verified"] not in queryset

    def test_by_username_is_case_insensitive(self):
        user = User.objects.create_user(
            "arsalan@example.com",
            "password123",
            username="Arsalan",
        )

        assert User.objects.by_username("ARSALAN").get() == user

    def test_by_email_is_case_insensitive(self):
        user = User.objects.create_user(
            "Arsalan@example.com",
            "password123",
        )

        assert User.objects.by_email(
            "arsalan@example.com",
        ).get() == user

    def test_get_by_username_returns_user(self):
        user = User.objects.create_user(
            "arsalan@example.com",
            "password123",
            username="arsalan",
        )

        assert User.objects.get_by_username("ARSALAN") == user

    def test_get_by_username_returns_none(self):
        assert User.objects.get_by_username(
            "does-not-exist",
        ) is None

    def test_searchable(self):
        user = User.objects.create_user(
            "arsalan@example.com",
            "password123",
            first_name="Arsalan",
        )

        assert user in User.objects.searchable("arsalan")

    def test_empty_search_returns_none(self):
        assert not User.objects.searchable(" ").exists()

    def test_deleted_users_are_hidden(self):
        user = User.objects.create_user(
            "deleted@example.com",
            "password123",
        )

        user.delete()

        assert not User.objects.filter(pk=user.pk).exists()

    def test_official_filters_by_role(self):
        official_role = Role.objects.get(slug="moderator")
        official = User.objects.create_user(
            "official-query@example.com",
            role=official_role,
        )
        member = User.objects.create_user("member-query@example.com")

        queryset = User.objects.official()
        assert official in queryset
        assert member not in queryset

    def test_by_role_accepts_slug(self):
        owner = User.objects.create_user(
            "owner-query@example.com",
            role=Role.objects.get(slug="owner"),
        )
        assert owner in User.objects.by_role("OWNER")

    def test_inactive_users_remain_queryable(self, users):
        assert users["inactive"] in User.objects.inactive()

    def test_default_manager_hides_soft_deleted_users(self):
        user = User.objects.create_user("soft-deleted@example.com")
        user.delete()
        assert not User.objects.filter(pk=user.pk).exists()
        assert User.all_objects.filter(pk=user.pk).exists()

    def test_queryset_delete_is_soft_delete(self):
        user = User.objects.create_user("queryset-delete@example.com")
        User.objects.filter(pk=user.pk).delete()
        assert not User.objects.filter(pk=user.pk).exists()
        assert User.all_objects.deleted().filter(pk=user.pk).exists()

