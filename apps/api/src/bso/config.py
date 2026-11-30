from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://bso:bso_dev@localhost:5432/bso"
    object_storage_url: str = "http://localhost:9000"
    object_storage_access_key: str = "bso_dev"
    object_storage_secret_key: str = "bso_dev_secret"
    object_storage_bucket: str = "bso"
    debug: bool = False


settings = Settings()
