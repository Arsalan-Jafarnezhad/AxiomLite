"""Migration regression tests for role assignment of legacy accounts."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor


@pytest.mark.django_db(transaction=True)
def test_legacy_group_members_are_mapped_to_roles():
    """Legacy official groups are translated while memberships are retained."""
    executor = MigrationExecutor(connection)
    latest_targets = executor.loader.graph.leaf_nodes()

    try:
        executor.migrate([("accounts", "0002_alter_user_managers")])
        old_apps = MigrationExecutor(connection).loader.project_state(
            [("accounts", "0002_alter_user_managers")],
        ).apps
        LegacyUser = old_apps.get_model("accounts", "User")
        LegacyRank = old_apps.get_model("accounts", "Rank")
        Group = old_apps.get_model("auth", "Group")

        founder_group, _ = Group._base_manager.get_or_create(name="Founder")
        manager_group, _ = Group._base_manager.get_or_create(name="Manager")

        founder = LegacyUser._base_manager.create(
            email="legacy-founder@example.com",
            username="legacy-founder",
            password="",
        )
        manager = LegacyUser._base_manager.create(
            email="legacy-manager@example.com",
            username="legacy-manager",
            password="",
        )
        member = LegacyUser._base_manager.create(
            email="legacy-member@example.com",
            username="legacy-member",
            password="",
        )
        superuser = LegacyUser._base_manager.create(
            email="legacy-superuser@example.com",
            username="legacy-superuser",
            password="",
            is_staff=True,
            is_superuser=True,
        )
        founder.groups.add(founder_group)
        manager.groups.add(manager_group)

        old_rank = LegacyRank._base_manager.create(
            name="Legacy Bronze",
            description="Existing global rank.",
            activation_level=4,
            priority=7,
            image="",
        )

        MigrationExecutor(connection).migrate([("accounts", "0003_role_and_role_permissions")])
        new_apps = MigrationExecutor(connection).loader.project_state(
            [("accounts", "0003_role_and_role_permissions")],
        ).apps
        User = new_apps.get_model("accounts", "User")
        Rank = new_apps.get_model("accounts", "Rank")

        assert User._base_manager.get(pk=founder.pk).role.slug == "owner"
        assert User._base_manager.get(pk=manager.pk).role.slug == "admin"
        assert User._base_manager.get(pk=member.pk).role.slug == "member"
        assert User._base_manager.get(pk=superuser.pk).role.slug == "owner"
        assert User._base_manager.get(pk=founder.pk).groups.filter(name="Founder").exists()

        migrated_rank = Rank._base_manager.get(pk=old_rank.pk)
        assert migrated_rank.role.slug == "member"
        assert migrated_rank.activation_level == 4
        assert migrated_rank.priority == 7
        assert migrated_rank.name == "Legacy Bronze"
    finally:
        MigrationExecutor(connection).migrate(latest_targets)
