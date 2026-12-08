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
