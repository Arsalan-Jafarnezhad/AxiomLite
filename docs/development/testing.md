# Testing

## Test runner

Tests use [pytest](https://docs.pytest.org/) with [pytest-django](https://pytest-django.readthedocs.io/). Run from the repository root:

```bash
pytest
```

Or with Django's test runner:

```bash
python configuration/manage.py test
```

## Test configuration

`configuration/conftest.py` configures pytest:

- Sets `DJANGO_SETTINGS_MODULE` to `configuration.settings`.
- Sets `SENTRY_SKIP=True` so Sentry is disabled during tests.
- Enables database access for all tests.
- Uses migrations for the test database (`django_db_use_migrations = True`).
- Seeds the default roles (Owner, Admin, Moderator, Member) required by the accounts app.

## Running a subset

```bash
pytest configuration/accounts
pytest configuration/weblog
pytest configuration/questions
```

## Writing tests

- Add tests for new functionality.
- Place tests inside each application's `tests/` package.
- Use `model_bakery` where available for test fixture creation.
- Keep tests consistent with the application's models, selectors, services, and API.
