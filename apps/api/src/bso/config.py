from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_HERE = Path(__file__).parent.parent.parent  # apps/api/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://bso:bso_dev@localhost:5432/bso"
    # Auth — JWT_SECRET has no default; set it in .env or the environment
    jwt_secret: str
    jwt_expire_minutes: int = 1440
    # Deployment environment. Production refuses dev identity and weak secrets (see below).
    # Required, no default: a deployment must say what it is (fail closed; S1 review).
    bso_env: Literal["development", "test", "production"]
    # Dev/test identity (M01-S1): username-only tokens from issuer "bso-dev". Off unless set,
    # and refused in production. No passwords exist anywhere (A09; H1 removed).
    dev_auth_enabled: bool = False
    # Comma-separated dev usernames that receive a global STEWARD grant on first login.
    dev_stewards: str = ""
    object_storage_url: str = "http://localhost:9000"
    object_storage_access_key: str = "bso_dev"
    object_storage_secret_key: str = "bso_dev_secret"
    object_storage_bucket: str = "bso"
    debug: bool = False
    providers_config_path: Path = _HERE / "providers.toml"

    # M02-S3 admission limits (single API process; see bso/admission.py).
    max_body_bytes: int = 1_048_576
    max_aoi_vertices: int = 10_000
    max_aoi_km2: float = 25_000.0  # about two Sentinel-2 tiles
    max_date_span_days: int = 3_660
    discovery_per_minute: int = 30
    registration_per_minute: int = 20
    dev_login_per_minute: int = 10
    max_upstream_concurrency: int = 4
    max_active_jobs_per_actor: int = 5
    max_active_jobs_total: int = 50
    # shortcut: until the M02-S5 worker moves jobs on, only jobs queued within this window count
    # towards quotas, so never-run jobs cannot lock an account (or everyone) out for good.
    job_quota_window_hours: int = 24
    provider_deadline_seconds: float = 45.0  # whole provider call, all requests and retries
    # M02-S4 raster delivery: TiTiler is reachable only from the API, on an internal network.
    tiler_url: str = ""  # e.g. http://tiler:80; empty = tiles answer 503
    products_bucket: str = "bso-products"  # tiles are served only from this bucket
    tiles_per_minute: int = 1200
    max_tiler_concurrency: int = 16  # tiler calls in flight; more answer 503 at once
    # Sized to the worker (M02-S5 review): NDVI peaks near 19 B/px, the child may use 1.5 GiB.
    max_job_pixels: float = 50_000_000.0  # budget at a nominal 10 m grid; not an effective resolution

    @property
    def dev_steward_set(self) -> frozenset[str]:
        return frozenset(u.strip() for u in self.dev_stewards.split(",") if u.strip())

    @model_validator(mode="after")
    def _fail_closed(self) -> "Settings":
        if len(self.jwt_secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")
        if self.bso_env == "production":
            if self.dev_auth_enabled or self.dev_stewards:
                raise ValueError("dev identity (DEV_AUTH_ENABLED / DEV_STEWARDS) is refused in production")
            if self.jwt_secret.startswith(("change-me", "test-only")):
                raise ValueError("JWT_SECRET is a placeholder; refused in production")
            # M02-S2B: no development defaults may reach production.
            if "bso_dev" in self.database_url or "localhost" in self.database_url or "<" in self.database_url:
                raise ValueError("DATABASE_URL is the development default; refused in production")
            if self.object_storage_access_key == "bso_dev" or self.object_storage_secret_key == "bso_dev_secret":
                raise ValueError("object storage credentials are the development defaults; refused in production")
            if self.debug:
                raise ValueError("DEBUG echoes SQL and parameters to logs; refused in production")
        return self


settings = Settings()  # type: ignore[call-arg]  # required fields come from the environment
