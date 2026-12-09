FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# uv pinned to the CI version; dependencies come from uv.lock (--locked fails on a stale lock).
RUN pip install --no-cache-dir uv==0.13.13
# rasterio's wheel links libexpat, which python:3.12-slim lacks (M02-S5 review B1).
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*

# Manifests, then dependencies, then source (see apps/api/Dockerfile): code edits do not re-download wheels.
COPY pyproject.toml uv.lock ./
COPY packages/domain/pyproject.toml packages/domain/pyproject.toml
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY worker/pyproject.toml worker/pyproject.toml
ENV UV_HTTP_TIMEOUT=300 UV_CONCURRENT_DOWNLOADS=2 UV_LINK_MODE=copy
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --package bso-worker --no-dev --no-install-workspace

COPY packages/ packages/
COPY worker/ worker/

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/worker/src:/app/packages/domain/src"

WORKDIR /app/worker

# Run as an unprivileged user (M02-S2B); the code and venv stay root-owned and read-only.
RUN useradd --system --uid 10001 --no-create-home bso && mkdir /scratch && chown 10001 /scratch
USER 10001
CMD ["python", "-m", "bso_worker.main"]
