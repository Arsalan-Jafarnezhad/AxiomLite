# Changelog

All notable changes to this project are documented here.

This project follows [Semantic Versioning](https://semver.org/).

## [0.4.0] - 2026-12-01

### Added

- Carrier-neutral shipment records, tracking timelines, signed HMAC webhook ingestion, and duplicate/out-of-order event protection.
- Provider-backed ZarinPal refund requests with local idempotency, partial refunds, immutable audit records, and explicit status reconciliation.
- Automatic paid-order invoice snapshots, staff invoice generation, and printable customer invoices.
- Advanced order search and filters for payment state, shipment state, invoice presence, and date range.
- Private staff order notes and a consolidated fulfilment/finance operations panel.

### Security

- Refund submission requires a configured ZarinPal GraphQL access token and a transaction session ID; ambiguous refund outcomes are blocked from resubmission until reconciled.
- Carrier webhook callbacks require HMAC-SHA256 signatures and stable provider event IDs.

---

## [0.3.1] - 2026-12-01

### Added
- Make `/catalog/products/` the canonical customer-facing product catalog with add-to-cart actions.
- Move product CRUD routes under staff-protected `/catalog/manage/products/` URLs.
- Redirect legacy `/catalog/store/` and former product-management routes to their replacement URLs.
- Add regression tests for storefront routing, cart submissions, and catalog admin rendering.

### Changed
- Update Python documentation, CI, release workflow, and Docker images for Python 3.15.2.
- Require Django 6.1.3 or newer in the 6.1 series for official Python 3.15 support.

### Fixed
- Pass interpolation arguments to static `format_html()` calls in product and discount admin displays.
- Make OffCode readonly admin values safe while creating a new discount code.

---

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

The current development version is `0.4.0`, recorded in the root `VERSION` file. Released changes are listed under their version heading; active work remains under `[Unreleased]`.

Do not modify Git history to assign versions to old commits. Git tags are the authoritative release identifiers. The initial release tag `v0.1.0` must be created explicitly by a maintainer; it is not created automatically.
