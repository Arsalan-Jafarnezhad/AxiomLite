# Development environment

## Prerequisites

- Python 3.13+
- Node.js and npm (for the Tailwind CSS frontend build)
- Redis (for Celery and caching; optional if background processing is disabled)
- A database (SQLite by default; PostgreSQL or MySQL optional)

## Setup

1. Clone the repository and create a Python virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate   # Windows
source .venv/bin/activate  # Linux / macOS
```

2. Install development dependencies:

```bash
pip install -r requirements/development.txt
```

3. Install frontend dependencies:

```bash
npm install
```

4. Create the local environment file:

```bash
cp configuration/.env.sample configuration/.env
```

Adjust `configuration/.env` as needed. Do not commit it.

5. Apply migrations and create a superuser:

```bash
python configuration/manage.py migrate
python configuration/manage.py createsuperuser
```

## Running the application

```bash
python configuration/manage.py runserver
```

The development server is normally available at `http://127.0.0.1:8000/`.

## Running Celery

Start Redis first, then:

```bash
celery -A configuration worker -l INFO
celery -A configuration beat -l INFO
```

## Frontend builds

```bash
# Production CSS build
npm run build:css

# Development CSS watcher
npm run dev:css

# Copy Material Symbols icons
npm run icons:copy