FROM python:3.15.2-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN useradd --create-home appuser \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements/ /app/requirements/

RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --no-cache-dir \
        -r requirements/production.txt \
        --index-url https://package-mirror.liara.ir/repository/pypi/simple

COPY . .

EXPOSE 8000

HEALTHCHECK CMD curl -f http://localhost:8000/healthz || exit 1

CMD ["gunicorn", "configuration.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "4"]
