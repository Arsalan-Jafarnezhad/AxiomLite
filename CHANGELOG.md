# Changelog

All notable changes to this project are documented here.

This project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Modular Django platform with authentication, catalog, weblog, questions, pricing, and core applications.
- Custom user model (`accounts.User`) using `public_id` as the JWT user identifier.
- Authentication and account management via Django Allauth (email-based login).
- Role-based authorization: `Role`, `Rank`, and `RolePermissionsBackend` granting role permissions through `user.has_perm()`.
- Account and profile management: sign in, sign up, sign out, dashboard, account editing, public profiles.
- Catalog: products, categories, product comments, orders, order items, discount codes, payments, and specifications.
- Weblog: articles, categories, tags, series, comments with moderation, reactions, bookmarks, SEO metadata, RSS feeds, and sitemaps.
- Questions: programming questions, languages, tags, test cases, submissions, and Docker-based sandboxed code execution.
- Pricing: plans, features, plan attributes, and FAQs.
- REST API layer powered by Django REST Framework and drf-spectacular (OpenAPI schema, Swagger UI, ReDoc).
- Versioned API URLs (`/api/v1/...`) under `configuration/api_urls.py`.
- Background task processing with Celery, Redis broker/result backend, and django-celery-beat.
- Docker and Docker Compose development and production configurations (`docker-compose.yml`, `docker-compose.prod.yml`).
- Gunicorn (WSGI), WhiteNoise (static files), and Sentry (monitoring) for production.
- Tailwind CSS and DaisyUI frontend stack managed with `npm`.
- pytest with pytest-django and model-bakery test suite across all applications.
- Root `VERSION` file as the single authoritative version source.
- `configuration/configuration/version.py` runtime version utility reading `VERSION`.

### Changed

- Requirements reorganized into `base.txt`, `development.txt`, and `production.txt`.
- Dockerfile installs from `requirements/production.txt`.

### Deprecated

None.

### Removed

None.

### Fixed

None.

### Security

None.

---

## Change categories

- **Added**: new backward-compatible features.
- **Changed**: changes to existing functionality.
- **Deprecated**: soon-to-be removed features.
- **Removed**: features removed in this release.
- **Fixed**: backward-compatible bug fixes.
- **Security**: vulnerability fixes.

## Versioning

Future releases follow Semantic Versioning:

- **PATCH**: backward-compatible bug fixes (`0.x.y` → `0.x.(y+1)`).
- **MINOR**: backward-compatible functionality (`0.x.0` → `0.(x+1).0`).
- **MAJOR**: incompatible changes (`x.0.0` → `(x+1).0.0`).

The current development version is `0.1.0`, recorded in the root `VERSION` file. All changes above are staged under `[Unreleased]` and will be moved into a versioned release heading when the first formal release is made.

Do not modify Git history to assign versions to old commits. Git tags are the authoritative release identifiers. The initial release tag `v0.1.0` must be created explicitly by a maintainer; it is not created automatically.
