-- Pre-create extensions at cluster init so the migrate service finds them available.
-- Alembic migration 0001 also runs these idempotently via CREATE EXTENSION IF NOT EXISTS.
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;
