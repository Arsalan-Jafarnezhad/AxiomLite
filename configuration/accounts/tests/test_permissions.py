"""Tests for Django permissions granted through account roles."""

import pytest
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings

from accounts.backends import RolePermissionsBackend
from accounts.models import Role, User

AUTH_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.backends.RolePermissionsBackend",
]


@pytest.fixture
def role_permission(db):
    content_type, _ = ContentType.objects.get_or_create(
        app_label="accounts",
        model="role",
    )
    permission, _ = Permission.objects.get_or_create(
        content_type=content_type,
        codename="manage_role_members",
        defaults={"name": "Can manage role members"},
    )
    return permission


@pytest.fixture
def auth_backends():
    with override_settings(AUTHENTICATION_BACKENDS=AUTH_BACKENDS):
        yield


@pytest.mark.django_db
class TestRolePermissionsBackend:
    """Verify role grants integrate with Django's permission API."""

    def test_role_permission_is_available_through_user_has_perm(self, role_permission, auth_backends):
        role = Role.objects.create(name="Membership Manager", slug="membership-manager")
        role.permissions.add(role_permission)
        user = User.objects.create_user("role-perm@example.com", role=role)

        assert user.has_perm("accounts.manage_role_members") is True
        assert user.has_perms(["accounts.manage_role_members"]) is True

    def test_role_without_permission_is_denied(self, auth_backends):
        user = User.objects.create_user("no-perm@example.com")
        assert user.has_perm("accounts.manage_role_members") is False

    def test_inactive_role_grants_no_permissions(self, role_permission, auth_backends):
        role = Role.objects.create(name="Temporary Manager", slug="temporary-manager")
        role.permissions.add(role_permission)
        role.is_active = False
        role.save(update_fields=["is_active"])
        user = User.objects.create_user("inactive-role-perm@example.com", role=role)

        assert user.has_perm("accounts.manage_role_members") is False

    def test_inactive_user_receives_no_role_permissions(self, role_permission, auth_backends):
        role = Role.objects.create(name="Inactive User Role", slug="inactive-user-role")
        role.permissions.add(role_permission)
        user = User.objects.create_user(
            "inactive-user@example.com",
            role=role,
            is_active=False,
        )

        assert RolePermissionsBackend().get_user_permissions(user) == set()
        assert user.has_perm("accounts.manage_role_members") is False

    def test_soft_deleted_user_receives_no_role_permissions(self, role_permission, auth_backends):
        role = Role.objects.create(name="Deleted User Role", slug="deleted-user-role")
        role.permissions.add(role_permission)
        user = User.objects.create_user("deleted-perm@example.com", role=role)
        user.delete()

        assert RolePermissionsBackend().get_user_permissions(user) == set()

    def test_object_level_permissions_are_not_granted(self, role_permission, auth_backends):
        role = Role.objects.create(name="Object Role", slug="object-role")
        role.permissions.add(role_permission)
        user = User.objects.create_user("object-role@example.com", role=role)

        assert RolePermissionsBackend().get_user_permissions(user, obj=object()) == set()

    def test_model_backend_group_permissions_still_work(self, role_permission, auth_backends):
        group = Group.objects.create(name="Existing Django Group")
        group.permissions.add(role_permission)
        user = User.objects.create_user("group-perm@example.com")
        user.groups.add(group)

        assert user.has_perm("accounts.manage_role_members") is True

    def test_role_permissions_support_module_checks(self, role_permission, auth_backends):
        role = Role.objects.create(name="Module Manager", slug="module-manager")
        role.permissions.add(role_permission)
        user = User.objects.create_user("module-perm@example.com", role=role)

        assert RolePermissionsBackend().has_module_perms(user, "accounts") is True
        assert user.has_module_perms("accounts") is True
        assert user.has_module_perms("auth") is False

    def test_role_permission_does_not_grant_django_staff_access(self, role_permission, auth_backends):
        role = Role.objects.create(name="Permission Only", slug="permission-only")
        role.permissions.add(role_permission)
        user = User.objects.create_user("permission-only@example.com", role=role)

        assert user.is_staff is False
        assert user.is_superuser is False

    def test_superuser_keeps_django_superuser_permissions(self, auth_backends):
        user = User.objects.create_superuser("root@example.com", "StrongPassword123!")
        assert user.has_perm("accounts.any_permission") is True
