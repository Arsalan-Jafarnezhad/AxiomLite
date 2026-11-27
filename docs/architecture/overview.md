# Architecture overview

AxiomLite is a modular Django web platform. The Django project lives under `configuration/` and uses the settings module `configuration.settings`.

## Framework and language versions

- Python 3.13+
- Django 6.x
- Django REST Framework
- Tailwind CSS (via `@tailwindcss/cli`) and DaisyUI for the frontend
- Vanilla JavaScript

## Project layout

```
configuration/
├── manage.py                 Django management entry point
├── configuration/            Django project package (settings, urls, wsgi, asgi, celery)
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   ├── asgi.py
│   ├── celery.py
│   └── ai.py                 Centralized LLM client configuration
├── accounts/                 Authentication, profiles, roles, ranks
├── core/                     Homepage and shared context processors
├── catalog/                  Products, orders, payments, discounts
├── weblog/                   Articles, comments, series, SEO
├── questions/                Programming questions and Docker-sandboxed execution
├── pricing/                  Plans, features, attributes
├── static/                   Static assets (CSS, JS, images, fonts)
├── tailwind/                 Tailwind input CSS
├── templates/                Base Django templates
├── conftest.py               Pytest configuration
└── .env                      Local environment file (gitignored)
```

Dependency files live at the repository root under `requirements/`:

```
requirements/
├── base.txt
├── development.txt
└── production.txt
```

## Applications

| Application | Responsibility |
|-------------|----------------|
| `accounts` | Authentication, user profiles, roles, role-based authorization, rank progression |
| `core` | Homepage and shared template context |
| `catalog` | Products, categories, orders, order items, discount codes, payments, specifications |
| `weblog` | Articles, categories, tags, series, comments, reactions, bookmarks, SEO, RSS, sitemaps |
| `questions` | Programming questions, languages, tags, test cases, submissions, sandboxed code execution |
| `pricing` | Pricing plans, features, attributes, FAQs |

See [applications.md](applications.md) for details on each application.

## Background processing

Background tasks are handled by Celery with Redis as the broker and result backend:

- `CELERY_BROKER_URL` — Redis connection for the task broker.
- `CELERY_RESULT_BACKEND` — Redis connection for task results.
- `django-celery-beat` — scheduled tasks backed by the database.

## Database

The database is configured through `DATABASE_URL` (preferred) or `DATABASE_ENGINE`. SQLite is the default for local development; PostgreSQL and MySQL are supported.

## Cache

Redis (`django-redis`) is the default cache backend (`REDIS_CACHE_URL`).

## Infrastructure

- Docker and Docker Compose for development and production (`docker-compose.yml`, `docker-compose.prod.yml`).
- Gunicorn as the production WSGI server.
- WhiteNoise for static files.
- Sentry (`sentry-sdk`) for error and performance monitoring.

See [infrastructure.md](infrastructure.md) for deployment architecture details.

## Testing

Tests use pytest with `pytest-django`. See [development/testing.md](../development/testing.md).
