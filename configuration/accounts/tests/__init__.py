"""Test suite exports for the accounts application."""

from .test_admin import (
    test_rank_is_registered_with_admin,
    test_role_is_registered_with_admin,
    test_user_admin_exposes_role_assignment,
    test_user_is_registered_with_custom_admin,
)
from .test_forms import (
    TestAccountForm,
    TestAccountLoginForm,
    TestAccountSignUpForm,
    TestProfileForm,
    TestRoleFormSafety,
)

from .test_managers import TestUserManager
from .test_models import TestUserModel
from .test_migrations import test_legacy_group_members_are_mapped_to_roles
from .test_permissions import TestRolePermissionsBackend
from .test_querysets import TestUserQuerySet
from .test_roles import TestProfileProgression, TestRankModel, TestRoleModel
from .test_utils import TestIDUtilities, TestUploadUtilities
from .test_views import TestAuthenticationViews, TestProfileView

__all__ = [
    "TestAccountForm",
    "TestAccountLoginForm",
    "TestAccountSignUpForm",
    "TestProfileForm",
    "TestRoleFormSafety",
    "TestUserManager",
    "TestUserModel",
    "TestRolePermissionsBackend",
    "TestUserQuerySet",
    "TestProfileProgression",
    "TestRankModel",
    "TestRoleModel",
    "TestIDUtilities",
    "TestUploadUtilities",
    "TestAuthenticationViews",
    "TestProfileView",
    "test_legacy_group_members_are_mapped_to_roles",
    "test_rank_is_registered_with_admin",
    "test_role_is_registered_with_admin",
    "test_user_admin_exposes_role_assignment",
    "test_user_is_registered_with_custom_admin",
]
