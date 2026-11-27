# AxiomLite AI Instructions

This file is the canonical repository-wide AI instruction file. AI coding agents working on this repository should read it first and follow it.

## Repository overview

**AxiomLite** is a modular Django web platform.

### Frameworks and languages

- Python 3.13+ (Django 6.x)
- Django REST Framework (DRF) for the REST API
- drf-spectacular for OpenAPI schema generation
- Tailwind CSS (via `@tailwindcss/cli`) and DaisyUI for the frontend
- Vanilla JavaScript

### Applications

The Django project lives under `configuration/`. Major Django applications:

- `accounts` — authentication, profiles, roles, rank progression
- `core` — homepage and shared context
- `catalog` — products, categories, orders, payments, discounts
- `weblog` — articles, comments, series, SEO
- `questions` — programming questions and Docker-sandboxed code execution
- `pricing` — pricing plans and features

### Database and background processing

- Database: configurable via `DATABASE_URL` or `DATABASE_ENGINE`; SQLite by default for local development, PostgreSQL/MySQL supported.
- Cache: Redis (`django-redis`).
- Background tasks: Celery with Redis broker and result backend; `django-celery-beat` for scheduled tasks.

### Deployment infrastructure

- Docker and Docker Compose (`docker-compose.yml`, `docker-compose.prod.yml`).
- Gunicorn (production WSGI), WhiteNoise (static files), Sentry (monitoring).
- Docker-based sandboxed execution for submitted code (`questions.execution`).

### Testing tools

- pytest with pytest-django (`configuration/conftest.py`).
- model-bakery for test fixtures.

### Project entry points

- `configuration/manage.py` — Django management commands (`DJANGO_SETTINGS_MODULE=configuration.settings`).
- `requirements/` — Python dependencies split into `base.txt`, `development.txt`, `production.txt`.
- `package.json` — frontend dependencies at the repository root.

## Engineering rules

Agents working on this repository must:

- Preserve the existing architecture unless a justified change is necessary.
- Prefer modular, maintainable implementation; avoid unnecessary abstractions.
- Follow existing conventions; reuse existing abstractions.
- Avoid introducing unnecessary dependencies.
- Consider security and performance in every change.
- Add tests for new functionality.
- Validate changes before declaring a task complete.
- Preserve migration integrity; do not alter existing application logic, models, migrations, APIs, templates, or frontend functionality unless strictly necessary for repository tooling.
- Never commit secrets, tokens, credentials, or `.env` contents.

## Mandatory skill usage

The backend skill at `.agents/skills/backend/` is a **mandatory engineering reference**, not an optional suggestion.

For every relevant backend task involving implementation, modification, refactoring, debugging, architecture, API development, database work, security, performance, reliability, testing, or code review:

1. **Read `.agents/skills/backend/SKILL.md`** before beginning implementation.
2. **Identify the relevant knowledge domains** (for example Django, databases, API, security, testing, performance, reliability, infrastructure).
3. **Read the corresponding domain `ROOT.md`** before making implementation decisions. Available domain references include:
   - Django: `.agents/skills/backend/django/ROOT.md`
   - Python: `.agents/skills/backend/python/ROOT.md`
   - Architecture: `.agents/skills/backend/architecture/ROOT.md`
   - Security: `.agents/skills/backend/security/ROOT.md`
   - Databases: `.agents/skills/backend/databases/ROOT.md`
   - Testing: `.agents/skills/backend/testing/ROOT.md`
   - API: `.agents/skills/backend/api/ROOT.md`
   - Performance: `.agents/skills/backend/performance/ROOT.md`
   - Reliability: `.agents/skills/backend/reliability/ROOT.md`
   - Infrastructure: `.agents/skills/backend/infrastructure/ROOT.md`
   - Caching: `.agents/skills/backend/caching/ROOT.md`
   - Messaging (Celery): `.agents/skills/backend/messaging/ROOT.md`
4. **Read relevant supporting documents** (neurons, playbooks, checklists) before making implementation decisions.
5. **Follow applicable architecture, security, reliability, performance, simplicity, and validation requirements.**
6. **Never claim to have read a document that you did not actually inspect.**
7. **Explain when an essential reference is unavailable.**
8. **Perform applicable validation** before declaring the task complete.

Non-code tasks should only use the skill when relevant. Do not demand that an agent read every reference file for every task; require complete reading of relevant references only.

## Source priority

Use this priority when information conflicts:

1. Repository source code
2. Tests
3. Configuration
4. Project documentation
5. `AGENTS.md`
6. `.agents/skills/backend/`
7. General knowledge
8. Assumptions

## General rules

- Inspect existing code before changing it.
- Treat user-controlled input as untrusted.
- Treat submitted programming code as untrusted.
- Do not invent APIs, models, settings, routes, or dependencies.
- Never expose secrets.
- Verify changes when possible.
- Do not claim tools or tests were used unless they were actually used.
