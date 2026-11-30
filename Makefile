.PHONY: up down migrate test lint typecheck fmt build

COMPOSE = docker compose -f infra/docker-compose.yml

up:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

migrate:
	$(COMPOSE) run --rm migrate

test:
	cd apps/api && uv run pytest

lint:
	uv run --package bso-api ruff check apps/api/src worker/src packages/domain/src

typecheck:
	uv run --package bso-api mypy apps/api/src worker/src packages/domain/src

fmt:
	uv run --package bso-api ruff format apps/api/src worker/src packages/domain/src

build:
	$(COMPOSE) build

logs:
	$(COMPOSE) logs -f api worker

tiler-up:
	$(COMPOSE) --profile tiler up -d tiler
