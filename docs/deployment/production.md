# Production deployment

## Stack

`docker-compose.prod.yml` runs a production-oriented stack:

- `postgres` (PostgreSQL 16) with resource limits
- `redis` (Redis 7) with password protection and append-only persistence
- `web` — Django + Gunicorn (2 replicas), builds from `Dockerfile`
- `celery-worker` (2 replicas, prefork pool)
- `celery-beat` (1 replica, database scheduler)

## Configuration

Production configuration is provided entirely through environment variables:

- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
- `REDIS_PASSWORD`
- `SECRET_KEY`, `ALLOWED_HOSTS`, `WEBSITE_TITLE`
- `EMAIL_*` SMTP settings
- `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`
- `SENTRY_DSN`, `SENTRY_ENVIRONMENT`

Do not commit real values to the repository. Provide them through the hosting platform or an environment file outside version control.

## Security settings enabled in production

- `DEBUG=0`
- `SECURE_SSL_REDIRECT=True`
- Secure session and CSRF cookies
- HSTS headers
- Sentry error and performance monitoring

## Running

```bash
docker compose -f docker-compose.prod.yml up --build
```

This Compose file is provided as a reference configuration. The actual production deployment target (platform, registry, orchestration) is specific to the hosting environment and is not defined by this repository.
