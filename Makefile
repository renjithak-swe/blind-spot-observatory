.PHONY: storage-check backup-drill image-scan compose-check up down migrate test test-db-up test-db-down lint typecheck fmt build migrate-roundtrip ratchet check-assets web-check web-security web-e2e ci-python ci-web ci-local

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

# env.py imports bso.config, whose Settings requires JWT_SECRET; migrations never use it.
ALEMBIC = cd apps/api && BSO_ENV=test BSO_ALLOW_DESTRUCTIVE_DOWNGRADE=1 DATABASE_URL="$$BSO_TEST_DATABASE_URL" JWT_SECRET="$${JWT_SECRET:-test-only-secret-not-for-production}" PYTHONPATH=src uv run --frozen alembic

test-db-up:
	@$(CHECK_TEST_DB) "$$BSO_TEST_DATABASE_URL"
	$(TEST_COMPOSE) up -d --quiet-pull --wait
	$(ALEMBIC) upgrade head

test-db-down:
	$(TEST_COMPOSE) down -v

test:
	cd apps/api && uv run --frozen pytest tests -q
	cd worker && PYTHONPATH=src uv run --frozen pytest tests -q

# CI steps: .github/workflows/ci.yml and scripts/ci_local.sh call only these targets.

migrate-roundtrip:
	@$(CHECK_TEST_DB) "$$BSO_TEST_DATABASE_URL"
	heads=$$($(ALEMBIC) heads) && echo "$$heads" && test "$$(echo "$$heads" | grep -c '(head)')" = 1
	$(ALEMBIC) upgrade head
	uv run --frozen python scripts/check_postgis.py head "$$BSO_TEST_DATABASE_URL"
	$(ALEMBIC) downgrade base
	uv run --frozen python scripts/check_postgis.py base "$$BSO_TEST_DATABASE_URL"
	$(ALEMBIC) upgrade 0019
	uv run --frozen python scripts/check_legacy_quarantine.py seed "$$BSO_TEST_DATABASE_URL"
	$(ALEMBIC) upgrade head
	uv run --frozen python scripts/check_legacy_quarantine.py verify "$$BSO_TEST_DATABASE_URL"
	$(ALEMBIC) downgrade base
	uv run --frozen python scripts/check_postgis.py base "$$BSO_TEST_DATABASE_URL"
	$(ALEMBIC) upgrade head
	uv run --frozen python scripts/check_postgis.py head "$$BSO_TEST_DATABASE_URL"

ratchet:
	uv run --frozen python scripts/lint_ratchet.py --self-test
	uv run --frozen python scripts/lint_ratchet.py

check-assets:
	python3 scripts/check_public_assets.py
	python3 scripts/check_editorial_assets.py

web-check:
	cd apps/web && npm ci && npm run typecheck && npm run build

# M02-S1A: AST guard against raw-HTML sinks + thumbnail policy unit tests (node --test).
web-security:
	cd apps/web && node scripts/check-html-sinks.mjs --self-test && node scripts/check-html-sinks.mjs && npm run test:unit

# Browser regressions (real map popup, thumbnail requests). Needs: npx playwright install chromium
web-e2e:
	cd apps/web && npx playwright test

ci-python: migrate-roundtrip test ratchet

ci-web: web-check check-assets web-security web-e2e

# M02-S2B: merged production compose config fails closed (renders only; nothing starts).
compose-check:
	uv run --frozen python scripts/check_compose_prod.py

# M02-S5 review B1: the worker image must import its raster stack as it runs in production.
# Owner item 3: real MinIO permissions, read-only TiTiler and a real Earth Search NDVI -> tile chain
# (disposable project bso-storagecheck; needs network to Earth Search; not part of ci-local).
storage-check:
	uv run --frozen python scripts/storage_check.py

# Owner item 2: backup -> post-backup withdrawal -> isolated restore (gate closed) -> reconcile.
backup-drill:
	uv run --frozen python scripts/backup.py drill

# Owner item 4: Trivy (pinned, sha256-checked) over every compose image and the built app images.
image-scan:
	uv run --frozen python scripts/image_scan.py --build

worker-image-check:
	docker build -q -f worker/Dockerfile -t bso-ci-worker . >/dev/null
	docker run --rm --read-only --tmpfs /tmp:size=64m --user 10001 --network none bso-ci-worker \
		python -c "import rasterio, numpy, bso_worker.jobs, bso_worker.ops, bso_worker.runner; print('worker-image: ok', rasterio.__gdal_version__)"
	docker image rm bso-ci-worker >/dev/null

ci-local:
	bash scripts/ci_local.sh

lint-workflows:
	bash scripts/ci_tool.sh actionlint
	bash scripts/ci_tool.sh zizmor --offline .github

secret-scan:
	bash scripts/ci_tool.sh gitleaks git --redact --no-banner .

dep-audit:
	uv run --frozen python scripts/image_scan.py --lockfiles

# Boots the images that would ship and checks they answer.
smoke:
	bash scripts/smoke.sh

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
