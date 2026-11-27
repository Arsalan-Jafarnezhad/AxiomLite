"""Pytest configuration for Django tests."""

import os
import sys

import django
import pytest

# Add the configuration directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set up Django before importing any models
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "configuration.settings")
os.environ.setdefault("SENTRY_SKIP", "True")

django.setup()


@pytest.fixture(scope="session")
def django_db_setup():
    """Override django_db_setup to use migrations."""
    pass


@pytest.fixture(autouse=True)
def enable_db_access_for_all_tests(db):
    """Enable database access for all tests."""
    pass


@pytest.fixture(scope="session")
def django_db_use_migrations():
    """Use migrations for test database."""
    return True


@pytest.fixture(autouse=True)
def _seed_default_roles(db):
    """Seed the default roles required by the accounts app."""
    from accounts.models import Role

    role_definitions = [
        {
            "name": "Owner",
            "slug": "owner",
            "description": "Platform owner role; configure its permissions explicitly.",
            "is_official": True,
            "is_default": False,
            "priority": 100,
        },
        {
            "name": "Admin",
            "slug": "admin",
            "description": "Platform administration role; configure its permissions explicitly.",
            "is_official": True,
            "is_default": False,
            "priority": 80,
        },
        {
            "name": "Moderator",
            "slug": "moderator",
            "description": "Community moderation role.",
            "is_official": True,
            "is_default": False,
            "priority": 50,
        },
        {
            "name": "Member",
            "slug": "member",
            "description": "Default role for registered users.",
            "is_official": False,
            "is_default": True,
            "priority": 0,
        },
    ]

    for definition in role_definitions:
        Role.objects.get_or_create(slug=definition["slug"], defaults=definition)