FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/home/laya/.cache/huggingface \
    TRANSFORMERS_CACHE=/home/laya/.cache/huggingface \
    USE_TF=0 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Cache pip downloads between Docker builds.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install torch \
        --index-url https://package-mirror.liara.ir/repository/pypi/simple

# Cache pip downloads between Docker builds.
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install "laya[serve]"

RUN mkdir -p /home/laya/.cache/huggingface

EXPOSE 8000

CMD ["laya-serve"]