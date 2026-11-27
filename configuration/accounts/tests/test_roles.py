"""Tests for authorization roles and role-scoped ranks."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.db.models.fields import NOT_PROVIDED
from unittest.mock import patch

from accounts.models import Profile, Rank, Role, User


@pytest.mark.django_db
class TestRoleModel:
    """Verify role lifecycle and user assignment behavior."""

    def test_user_role_field_has_no_database_backed_model_default(self):
        """Constructing User must not query Role before initial migrations."""
        assert User._meta.get_field("role").default is NOT_PROVIDED

        with patch.object(Role, "get_default") as get_default:
            user = User()

        assert user.role_id is None
        get_default.assert_not_called()

    def test_direct_user_save_assigns_the_default_role(self):
        """Signup flows that call model.save() directly still get a role."""
        user = User(email="direct-save@example.com")
        user.save()

        assert user.role == Role.get_default()

    def test_default_roles_are_seeded(self):
        assert Role.objects.get(slug="owner").is_official is True
        assert Role.objects.get(slug="admin").is_official is True
        assert Role.objects.get(slug="moderator").is_official is True
        member = Role.get_default()
        assert member.slug == "member"
        assert member.is_default is True

    def test_role_slug_is_generated_from_name(self):
        role = Role.objects.create(name="Content Editor")
        assert role.slug == "content-editor"

    def test_role_slug_is_normalized(self):
        role = Role.objects.create(name="Content Editor", slug="Content_Editor")
        assert role.slug == "content-editor"

    def test_role_requires_a_valid_slug(self):
        role = Role(name="Symbols only", slug="!!!")
        with pytest.raises(ValidationError, match="valid slug"):
            role.save()

    def test_setting_a_new_default_demotes_the_previous_default(self):
        previous_default = Role.get_default()
        replacement = Role.objects.create(
            name="Community Member",
            slug="community-member",
            is_default=True,
        )

        previous_default.refresh_from_db()
        assert previous_default.is_default is False
        assert Role.get_default() == replacement

    def test_database_prevents_multiple_default_roles(self):
        replacement = Role.objects.create(
            name="Community Member",
            slug="community-member",
            is_default=True,
        )
        owner = Role.objects.get(slug="owner")
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Role.objects.filter(pk=owner.pk).update(is_default=True)
        replacement.refresh_from_db()
        assert replacement.is_default is True

    def test_database_prevents_inactive_default_role(self):
        role = Role.get_default()
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Role.objects.filter(pk=role.pk).update(is_active=False)

    def test_default_role_cannot_be_deleted(self):
        role = Role.get_default()
        with pytest.raises(ValidationError, match="cannot be deleted"):
            role.delete()

    def test_default_role_must_remain_active(self):
        role = Role.get_default()
        role.is_active = False
        with pytest.raises(ValidationError, match="must remain active"):
            role.full_clean()
        with pytest.raises(ValidationError, match="must remain active"):
            role.save()

    def test_role_deletion_is_protected_when_assigned(self):
        role = Role.objects.create(name="Support", slug="support")
        User.objects.create_user("support@example.com", role=role)
        with pytest.raises(ProtectedError):
            role.delete()

    def test_user_count(self):
        role = Role.objects.create(name="Support", slug="support")
        User.objects.create_user("support1@example.com", role=role)
        User.objects.create_user("support2@example.com", role=role)
        assert role.user_count == 2

    def test_new_user_receives_default_role(self):
        user = User.objects.create_user("member@example.com")
        assert user.role == Role.get_default()

    def test_user_can_be_created_with_an_explicit_role(self):
        role = Role.objects.get(slug="owner")
        user = User.objects.create_user("owner@example.com", role=role)
        assert user.role == role
        assert user.has_role("owner")
        assert user.has_role(role)
        assert user.is_owner is True

    def test_admin_helper_matches_only_admin_role(self):
        admin = User.objects.create_user(
            "admin-role@example.com",
            role=Role.objects.get(slug="admin"),
        )
        owner = User.objects.create_user(
            "owner-role@example.com",
            role=Role.objects.get(slug="owner"),
        )

        assert admin.is_admin is True
        assert owner.is_admin is False

    def test_official_status_comes_from_role(self):
        official = User.objects.create_user(
            "official@example.com",
            role=Role.objects.get(slug="moderator"),
        )
        member = User.objects.create_user("member2@example.com")

        assert official.is_official is True
        assert member.is_official is False

    def test_inactive_role_is_not_official(self):
        role = Role.objects.get(slug="moderator")
        role.is_active = False
        role.save(update_fields=["is_active"])
        user = User.objects.create_user("inactive-role@example.com", role=role)
        assert user.is_official is False


@pytest.mark.django_db
class TestRankModel:
    """Verify rank thresholds and role isolation."""

    def test_rank_is_linked_to_role(self):
        role = Role.objects.create(name="Creator", slug="creator")
        rank = Rank.objects.create(
            role=role,
            name="Novice",
            activation_level=0,
            priority=1,
        )
        assert rank.role == role
        assert rank in role.ranks.all()

    def test_same_priority_is_allowed_for_different_roles(self):
        first_role = Role.objects.create(name="Role One", slug="role-one")
        second_role = Role.objects.create(name="Role Two", slug="role-two")
        Rank.objects.create(role=first_role, name="First", activation_level=0, priority=1)
        Rank.objects.create(role=second_role, name="Second", activation_level=0, priority=1)

    def test_priority_must_be_unique_within_a_role(self):
        role = Role.objects.create(name="Reviewer", slug="reviewer")
        Rank.objects.create(role=role, name="First", activation_level=0, priority=1)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Rank.objects.create(role=role, name="Second", activation_level=2, priority=1)

    def test_rank_names_are_case_insensitively_unique_per_role(self):
        role = Role.objects.create(name="Analyst", slug="analyst")
        Rank.objects.create(role=role, name="Beginner", activation_level=0, priority=1)
        with pytest.raises(IntegrityError):
            with transaction.atomic():
                Rank.objects.create(role=role, name="BEGINNER", activation_level=1, priority=2)

    def test_rank_names_can_repeat_across_roles(self):
        first_role = Role.objects.create(name="First Role", slug="first-role")
        second_role = Role.objects.create(name="Second Role", slug="second-role")
        first = Rank.objects.create(
            role=first_role,
            name="Beginner",
            activation_level=0,
            priority=1,
        )
        second = Rank.objects.create(
            role=second_role,
            name="Beginner",
            activation_level=0,
            priority=1,
        )
        assert first.pk != second.pk

    def test_user_rank_uses_role_and_highest_unlocked_level(self):
        role = Role.objects.create(name="Owner Track", slug="owner-track")
        other_role = Role.objects.create(name="Member Track", slug="member-track")
        first = Rank.objects.create(
            role=role,
            name="Initiate",
            activation_level=0,
            priority=1,
        )
        second = Rank.objects.create(
            role=role,
            name="Experienced",
            activation_level=3,
            priority=2,
        )
        next_rank = Rank.objects.create(
            role=role,
            name="Veteran",
            activation_level=8,
            priority=3,
        )
        Rank.objects.create(
            role=other_role,
            name="Member",
            activation_level=0,
            priority=1,
        )

        user = User.objects.create_user("ranked@example.com", role=role)
        profile = user.profile
        profile.level = 5
        profile.save(update_fields=["level"])
        user.refresh_from_db()

        assert profile.rank == second
        assert user.rank == second
        assert profile.next_rank == next_rank
        assert first.activation_level < second.activation_level

    def test_rank_is_none_before_first_threshold(self):
        role = Role.objects.create(name="Level Track", slug="level-track")
        Rank.objects.create(
            role=role,
            name="Starter",
            activation_level=2,
            priority=1,
        )
        user = User.objects.create_user("below-rank@example.com", role=role)
        user.profile.level = 1
        user.profile.save(update_fields=["level"])
        assert user.profile.rank is None

    def test_rank_for_user_without_profile_returns_none(self):
        role = Role.objects.create(name="No Profile", slug="no-profile")
        user = User.objects.create_user("no-profile@example.com", role=role)
        Profile.all_objects.filter(user=user).delete()
        user.refresh_from_db()
        assert Rank.for_user(user) is None


@pytest.mark.django_db
class TestProfileProgression:
    """Verify points, levels, and the resulting rank selection."""

    def test_adding_points_updates_level(self):
        user = User.objects.create_user("points@example.com")
        user.profile.add_points(100)
        user.profile.refresh_from_db()
        assert user.profile.points == 100
        assert user.profile.level == 1

    def test_removing_points_updates_level_and_clamps_at_zero(self):
        user = User.objects.create_user("remove-points@example.com")
        user.profile.add_points(210)
        user.profile.remove_points(110)
        user.profile.refresh_from_db()
        assert user.profile.points == 100
        assert user.profile.level == 1
        user.profile.remove_points(1000)
        user.profile.refresh_from_db()
        assert user.profile.points == 0
        assert user.profile.level == 0

    @pytest.mark.parametrize("amount", [0, -1, -100])
    def test_non_positive_point_changes_are_ignored(self, amount):
        user = User.objects.create_user(f"points-{abs(amount)}@example.com")
        user.profile.add_points(amount)
        user.profile.remove_points(amount)
        user.profile.refresh_from_db()
        assert user.profile.points == 0
        assert user.profile.level == 0
