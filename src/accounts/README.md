# Accounts application

This is the complete `accounts` Django app, including account/profile models,
authorization roles, role-scoped progression ranks, web views, API, admin,
migrations, templates, and tests.

## Role and rank design

- **Role** is an authorization concept. A user has exactly one role.
- **Rank** is a progression milestone within a role. It is resolved from the
  user's profile level and is not stored as a second, potentially stale,
  foreign key on the user.
- A user's current rank is available as `user.rank` or `user.profile.rank`.
- The next unlocked milestone is available as `user.profile.next_rank`.
- `Role.permissions` contains Django `auth.Permission` records granted to
  users with that active role.
- `Role.is_official` controls the public `user.is_official` indicator.
- `is_staff` and `is_superuser` retain their normal Django meaning. Assigning an
  Owner/Admin role does not silently grant Django admin access or all
  permissions.

The migration creates these initial roles:

| Role | Slug | Official | Default |
|---|---|---:|---:|
| Owner | `owner` | Yes | No |
| Admin | `admin` | Yes | No |
| Moderator | `moderator` | Yes | No |
| Member | `member` | No | Yes |

You can add, rename, deactivate, and configure roles in Django admin. The
`Member` default role cannot be deleted while it is the configured default.
The database enforces that at most one role is marked as default.

## Required project settings integration

To make role permissions participate in `user.has_perm()`, append the role
backend to the project's existing `AUTHENTICATION_BACKENDS`. Keep
`ModelBackend` and any existing allauth/custom backends:

```python
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "accounts.backends.RolePermissionsBackend",
    # Keep any other authentication backends already used by the project.
]
```

The role backend grants permissions assigned through `Role.permissions`.
It does not implement object-level permissions. Django's regular groups and
per-user permissions continue to work through `ModelBackend`.

Django admin access still requires `is_staff=True`; superuser bypass still
requires `is_superuser=True`. Newly created superusers default to Owner. Do not
treat role names alone as a security boundary—assign only the exact permissions
each role should have. Role priority is display ordering, not permission
inheritance.

## Migration behavior

Run the normal project migration command after replacing the existing app:

```console
python manage.py migrate accounts
```

Migration `0003_role_and_role_permissions`:

1. Creates the Role model and role-permission relation.
2. Creates Owner, Admin, Moderator, and Member roles.
3. Assigns existing users in legacy `Founder` or `Owner` groups and existing
   Django superusers to Owner.
4. Assigns existing users in the legacy `Manager` group and remaining Django
   staff users to Admin, unless they already matched the Owner role.
5. Assigns all remaining users to Member.
6. Assigns old global ranks to Member, preserving their names, thresholds,
   images, and priorities.
7. Retains the old Django group memberships and permissions; it does not delete
   or rewrite groups.

After migration, review existing `Rank` records in admin and change their role
where they belong to a different progression track.

## Rank progression

Each Rank belongs to one Role and has a minimum `activation_level`. The
current rank is selected from that role's ranks where
`activation_level <= profile.level`, ordered by the highest activation level,
then priority. `next_rank` returns the smallest higher activation level.

Rank names and priorities are unique within a role, so different roles can
reuse names and priorities for separate progression tracks. Role priority is
for admin/display ordering only; it does not create an implicit hierarchy or
inherit permissions from another role.

## Self-service safety

The account edit form, signup form, and account API do not allow users to set
their own role. Role assignment is an administrative operation. The API returns
role name, slug, and official status as read-only account metadata.

## Tests

From the directory containing `manage.py`, run:

```console
pytest accounts
```

The added tests cover role defaults and constraints, assignment, official
status, permission backend behavior, role-scoped ranks, rank progression,
self-service privilege-escalation prevention, admin registration, and the
legacy-group data migration.

## Migration startup fix

Migration `0004_remove_database_queries_from_role_defaults` removes the
database-querying field defaults introduced in migration 0003. The role table
is no longer queried during `User()` construction, `manage.py check`, or
`makemigrations`. When a new user is saved without an explicit role,
`User.save()` resolves the active default role. Rank records require an explicit
role.

Run migrations from the directory containing `manage.py`:

```console
python manage.py migrate
python manage.py makemigrations --check --dry-run
python manage.py check
```
