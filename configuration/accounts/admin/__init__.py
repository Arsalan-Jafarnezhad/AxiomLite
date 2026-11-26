"""Admin registrations for the accounts application."""

from .address import AddressAdmin
from .profile import ProfileAdmin
from .rank import RankAdmin
from .role import RoleAdmin
from .user import CustomUserAdmin, UserAdmin

__all__ = [
    "AddressAdmin",
    "ProfileAdmin",
    "RankAdmin",
    "RoleAdmin",
    "CustomUserAdmin",
    "UserAdmin",
]
