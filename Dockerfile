# CI container-test only: this image is built and smoke-tested in CI; the live
# alwaysdata host deploys from a checkout, not from this image.
FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e

ARG APP_REVISION=

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080 \
    DATABASE_URL=sqlite:////data/flop7.db \
    MIGRATE_ON_START=1 \
    APP_REVISION=${APP_REVISION}

# Apply Debian security fixes to the pinned base (Trivy fails on fixable
# HIGH/CRITICAL findings in the container-test gate).
RUN apt-get update \
 && apt-get -y --no-install-recommends upgrade \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --require-hashes -r requirements.txt \
 && python -m pip uninstall -y pip setuptools

COPY app ./app

RUN mkdir -p /data && chown -R nobody:nogroup /app /data
USER nobody

EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port \"${PORT}\""]
