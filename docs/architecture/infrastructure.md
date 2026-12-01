# Infrastructure

## Deployment architecture

A typical deployment is organized as:

- A reverse proxy / entry point terminates TLS and forwards traffic to the application server.
- Gunicorn serves the Django application (`configuration.wsgi:application`).
- WhiteNoise serves static files in production (configurable via `STATICFILES_STORAGE_BACKEND`).
- Object storage (S3-compatible, via `django-storages` / `boto3`) is available for media.
- PostgreSQL is the production database; SQLite is used by default in local development.
- Redis serves the cache, Celery broker, and Celery result backend.
- Celery workers and Celery Beat process background and scheduled tasks.
- Sentry (`sentry-sdk`) monitors application errors and performance.

## Docker

The repository includes two Compose files:

- `docker-compose.yml` — development stack (postgres, redis, web, celery-worker, celery-beat, tailwind).
- `docker-compose.prod.yml` — production-oriented stack (postgres, redis, web, celery-worker, celery-beat).

The root `Dockerfile` builds the application image from `python:3.15.2-slim` and runs Gunicorn against `configuration.wsgi:application`.

### Questions execution

The `questions` application includes Docker-based sandboxed execution infrastructure under `configuration/questions/docker/` (Python sandbox image and entrypoint).

## Environment variables

Environment variables are read from `configuration/.env` (local) or the hosting platform's environment. Values must never be committed to the repository.

Relevant variables include (documented by name only; values are environment-specific):

- `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `WEBSITE_TITLE`
- `DATABASE_URL` / `DATABASE_ENGINE` and database connection settings
- `REDIS_CACHE_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- `EMAIL_*` email settings
- `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`
- `SECURE_*` Django security settings
- `SENTRY_DSN`, `SENTRY_ENVIRONMENT`
- `QUESTIONS_*` questions execution limits
- `LM_STUDIO_*` LLM client settings
- `API_TITLE`, `API_VERSION`, `API_DESCRIPTION`

See `configuration/.env.sample` for the full list of variable names and defaults. Secrets such as `SECRET_KEY`, `DATABASE_PASSWORD`, `EMAIL_HOST_PASSWORD`, and `SENTRY_DSN` must be set through the environment, never in source control.
