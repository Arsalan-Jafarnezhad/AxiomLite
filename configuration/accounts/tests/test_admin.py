"""Tests for accounts Django admin registrations and configuration."""

from django.contrib import admin

from accounts.admin.role import RoleAdmin
from accounts.admin.rank import RankAdmin
from accounts.admin.user import CustomUserAdmin
from accounts.models import Rank, Role, User


def test_role_is_registered_with_admin():
    assert isinstance(admin.site._registry[Role], RoleAdmin)


def test_rank_is_registered_with_admin():
    assert isinstance(admin.site._registry[Rank], RankAdmin)


def test_user_is_registered_with_custom_admin():
    assert isinstance(admin.site._registry[User], CustomUserAdmin)


def test_user_admin_exposes_role_assignment():
    assert "role" in CustomUserAdmin.list_display
    assert "role" in CustomUserAdmin.list_filter
    assert "role" in str(CustomUserAdmin.fieldsets)
