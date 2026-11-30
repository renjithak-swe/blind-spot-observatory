FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app

RUN pip install --no-cache-dir uv

# Copy workspace definition first for layer caching
COPY pyproject.toml ./
COPY packages/ packages/
COPY apps/api/ apps/api/

RUN uv sync --package bso-api --no-dev

ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/apps/api/src:/app/packages/domain/src"

WORKDIR /app/apps/api
CMD ["uvicorn", "bso.main:app", "--host", "0.0.0.0", "--port", "8000"]
