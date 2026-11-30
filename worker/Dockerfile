FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app

RUN pip install --no-cache-dir uv

COPY pyproject.toml ./
COPY packages/ packages/
COPY worker/ worker/

RUN uv sync --package bso-worker --no-dev

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/worker/src:/app/packages/domain/src"

WORKDIR /app/worker
CMD ["python", "-m", "bso_worker.main"]
