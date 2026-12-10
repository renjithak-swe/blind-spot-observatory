FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# uv pinned to the CI version; dependencies come from uv.lock (--locked fails on a stale lock).
RUN pip install --no-cache-dir uv==0.13.13

# Layer order is the build speed: manifests first, dependencies next, source last. A source edit then rebuilds
# only the final COPY; a changed uv.lock re-resolves, but the cache mount keeps already-downloaded wheels.
# rasterio's wheel (terrain summary) links libexpat, which python:3.12-slim lacks.
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
COPY packages/domain/pyproject.toml packages/domain/pyproject.toml
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY worker/pyproject.toml worker/pyproject.toml

# Slow links: uv's default 30 s read timeout fails large wheels. Set here, after the pip layer, so that layer stays cached.
ENV UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=2 UV_LINK_MODE=copy
# --no-install-workspace: third-party dependencies only; our own code is found through PYTHONPATH below.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --package bso-api --no-dev --no-install-workspace

COPY packages/ packages/
COPY apps/api/ apps/api/

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/apps/api/src:/app/packages/domain/src"

WORKDIR /app/apps/api

# Run as an unprivileged user (M02-S2B); the code and venv stay root-owned and read-only.
RUN useradd --system --uid 10001 --no-create-home bso
USER 10001
# --no-proxy-headers: the client address is the TCP peer; X-Forwarded-For is never trusted (M02-S3).
CMD ["uvicorn", "bso.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
