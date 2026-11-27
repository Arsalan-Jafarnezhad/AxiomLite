# Development deployment

## Stack

`docker-compose.yml` runs:

- `postgres` (PostgreSQL 16)
- `redis` (Redis 7)
- `web` — Django + Gunicorn (builds from `Dockerfile`, context `.`)
- `celery-worker`
- `celery-beat`
- `tailwind` — Tailwind CSS development watcher

## Running

```bash
docker compose up --build
```

Services expose:

- Web: port `8000`
- PostgreSQL: port `5432`
- Redis: port `6379`

Environment variables are taken from the shell or a `.env` file at the repository root. `docker-compose.yml` provides development defaults for non-secret values.

## Notes

- The `web` and Celery services mount the repository into the container and enable Docker Compose file watching for development.
- `.env`, `db.sqlite3`, caches, and build artifacts are excluded from the image by `.dockerignore`.
- Do not use the development Compose file in production.
