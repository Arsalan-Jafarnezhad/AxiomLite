"""Django authentication backend for role-granted permissions."""

from django.contrib.auth.backends import BaseBackend


class RolePermissionsBackend(BaseBackend):
    """Expose a user's role permissions through Django's permission API.

    Keep ``ModelBackend`` enabled as well to retain normal Django user and
    group permissions. This backend adds permissions attached to ``User.role``.
    """

    def get_user_permissions(self, user_obj, obj=None) -> set[str]:
        """Return permissions granted by the user's active role."""
        if (
            obj is not None
            or not getattr(user_obj, "is_active", False)
            or getattr(user_obj, "is_deleted", False)
            or not getattr(user_obj, "role_id", None)
        ):
            return set()

        role = user_obj.role
        if not role.is_active:
            return set()

        return {
            f"{app_label}.{codename}"
            for app_label, codename in role.permissions.values_list(
                "content_type__app_label",
                "codename",
            )
        }

    def get_group_permissions(self, user_obj, obj=None) -> set[str]:
        """Role permissions are distinct from Django group permissions."""
        return set()

    def get_all_permissions(self, user_obj, obj=None) -> set[str]:
        """Return the complete permission set contributed by this backend."""
        return self.get_user_permissions(user_obj, obj=obj)

    def has_module_perms(self, user_obj, app_label: str) -> bool:
        """Return whether the role grants any permission in ``app_label``."""
        if not getattr(user_obj, "is_active", False):
            return False

        prefix = f"{app_label}."
        return any(
            permission.startswith(prefix)
            for permission in self.get_all_permissions(user_obj)
        )

    async def ahas_module_perms(self, user_obj, app_label: str) -> bool:
        """Async counterpart of :meth:`has_module_perms`."""
        if not getattr(user_obj, "is_active", False):
            return False

        prefix = f"{app_label}."
        permissions = await self.aget_all_permissions(user_obj)
        return any(permission.startswith(prefix) for permission in permissions)
