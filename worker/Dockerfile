FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONUNBUFFERED=1
WORKDIR /app

# uv pinned to the CI version; dependencies come from uv.lock (--locked fails on a stale lock).
RUN pip install --no-cache-dir uv==0.13.13

COPY pyproject.toml uv.lock ./
COPY packages/ packages/
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY worker/ worker/

RUN uv sync --locked --package bso-worker --no-dev

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/worker/src:/app/packages/domain/src"

WORKDIR /app/worker

# Run as an unprivileged user (M02-S2B); the code and venv stay root-owned and read-only.
RUN useradd --system --uid 10001 --no-create-home bso
USER 10001
CMD ["python", "-m", "bso_worker.main"]
