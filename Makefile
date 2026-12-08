.PHONY: up down migrate test test-db-up test-db-down lint typecheck fmt build

COMPOSE = docker compose -f infra/docker-compose.yml

up:
	$(COMPOSE) up --build -d

down:
	$(COMPOSE) down

migrate:
	$(COMPOSE) run --rm migrate

# Tests run only against the disposable bso-test DB (guarded in tests/conftest.py).
TEST_COMPOSE = docker compose -p bso-test -f infra/docker-compose.test.yml
export BSO_TEST_DB_PASSWORD ?= bso_test_only
export BSO_TEST_DATABASE_URL ?= postgresql+asyncpg://bso_test:$(BSO_TEST_DB_PASSWORD)@127.0.0.1:55432/bso_test

# Same rule as the conftest guard, parsed by SQLAlchemy (decoded query keys).
CHECK_TEST_DB = uv run --frozen python -c "import sys; from sqlalchemy.engine import make_url; u = make_url(sys.argv[1]); ok = (u.database or '').endswith('_test') and not {'database', 'dbname'} & {k.lower() for k in u.query}; sys.exit(0 if ok else 'refusing: BSO_TEST_DATABASE_URL must name a *_test database')"

test-db-up:
	@$(CHECK_TEST_DB) "$$BSO_TEST_DATABASE_URL"
	$(TEST_COMPOSE) up -d --quiet-pull --wait
	cd apps/api && DATABASE_URL="$$BSO_TEST_DATABASE_URL" PYTHONPATH=src uv run --frozen alembic upgrade head

test-db-down:
	$(TEST_COMPOSE) down -v

test:
	cd apps/api && uv run --frozen pytest tests -q
	cd worker && PYTHONPATH=src uv run --frozen pytest tests -q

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
