"""Tests for accounts managers."""

import pytest

from accounts.models import Role, User


@pytest.mark.django_db
class TestUserManager:
    """Test UserManager behavior."""

    def test_create_user_requires_email(self):
        with pytest.raises(ValueError, match="Email required"):
            User.objects.create_user(
                "",
                "password123",
            )

    def test_create_user_normalizes_email(self):
        user = User.objects.create_user(
            "Jane.Doe@EXAMPLE.COM",
            "password123",
        )

        assert user.email == "Jane.Doe@example.com"

    def test_create_user_sets_password(self):
        user = User.objects.create_user(
            "jane@example.com",
            "password123",
        )

        assert user.check_password("password123")

    def test_create_user_without_password_uses_unusable_password(self):
        user = User.objects.create_user(
            "jane@example.com",
        )

        assert not user.has_usable_password()

    def test_create_user_generates_username(self):
        user = User.objects.create_user(
            "Jane.Doe@example.com",
            "password123",
        )

        assert user.username == "janedoe"

    def test_create_superuser_sets_required_flags(self):
        user = User.objects.create_superuser(
            "admin@example.com",
            "password123",
        )

        assert user.is_staff is True
        assert user.is_superuser is True
        assert user.is_active is True

    def test_create_superuser_requires_password(self):
        with pytest.raises(
            ValueError,
            match="Superuser password required",
        ):
            User.objects.create_superuser(
                "admin@example.com",
                "",
            )

    def test_create_superuser_rejects_non_staff(self):
        with pytest.raises(
            ValueError,
            match="is_staff=True",
        ):
            User.objects.create_superuser(
                "admin@example.com",
                "password123",
                is_staff=False,
            )

    def test_create_superuser_rejects_non_superuser(self):
        with pytest.raises(
            ValueError,
            match="is_superuser=True",
        ):
            User.objects.create_superuser(
                "admin@example.com",
                "password123",
                is_superuser=False,
            )

    def test_all_objects_includes_deleted_users(self):
        user = User.objects.create_user(
            "deleted@example.com",
            "password123",
        )

        user.delete()

        assert not User.objects.filter(pk=user.pk).exists()
        assert User.all_objects.filter(pk=user.pk).exists()

    def test_create_user_uses_default_role(self):
        user = User.objects.create_user("default-role@example.com")
        assert user.role.slug == "member"

    def test_create_user_accepts_explicit_role(self):
        role = Role.objects.get(slug="admin")
        user = User.objects.create_user("explicit-role@example.com", role=role)
        assert user.role == role

    def test_inactive_user_is_not_hidden_by_default_manager(self):
        user = User.objects.create_user("inactive-manager@example.com", is_active=False)
        assert User.objects.inactive().filter(pk=user.pk).exists()

    def test_create_superuser_defaults_to_owner_role(self):
        user = User.objects.create_superuser("root-role@example.com", "StrongPassword123!")
        assert user.role.slug == "owner"
        assert user.is_owner is True

