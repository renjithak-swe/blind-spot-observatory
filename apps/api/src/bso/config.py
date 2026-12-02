from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

_HERE = Path(__file__).parent.parent.parent  # apps/api/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://bso:bso_dev@localhost:5432/bso"
    # Auth — JWT_SECRET has no default; set it in .env or the environment
    jwt_secret: str
    jwt_expire_minutes: int = 1440
    steward_username: str = "steward"
    steward_password: str = "steward123"
    contributor_username: str = "contributor"
    contributor_password: str = "contributor123"
    object_storage_url: str = "http://localhost:9000"
    object_storage_access_key: str = "bso_dev"
    object_storage_secret_key: str = "bso_dev_secret"
    object_storage_bucket: str = "bso"
    debug: bool = False
    providers_config_path: Path = _HERE / "providers.toml"


settings = Settings()
