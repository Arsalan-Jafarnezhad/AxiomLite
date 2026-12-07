FROM python:3.15.2-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_INDEX=1

WORKDIR /workspace

# The official slim image starts as root. Prepare the entrypoint, then drop
# privileges before the container starts executing untrusted submissions.
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh

USER 65534:65534

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
