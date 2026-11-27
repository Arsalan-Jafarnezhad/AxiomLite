# Migrations

## Creating migrations

After changing models, create migrations:

```bash
python configuration/manage.py makemigrations
```

Review the generated migration files before committing.

## Applying migrations

```bash
python configuration/manage.py migrate
```

## Checking for missing migrations

In CI, verify that the model state matches the migrations without applying them:

```bash
python configuration/manage.py makemigrations --check --dry-run
```

## Migration guidelines

- Keep migrations backward-compatible where possible.
- Do not edit or squash migrations that have already been applied in shared environments without a justified reason.
- Run `python configuration/manage.py check` after migrating to verify project consistency.
- Preserve migration integrity; data migrations should handle existing data safely (for example, the accounts role migration maps legacy groups and superusers to roles).
