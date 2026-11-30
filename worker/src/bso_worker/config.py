from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # asyncpg uses postgresql:// (not postgresql+asyncpg://)
    database_url: str = "postgresql://bso:bso_dev@localhost:5432/bso"
    poll_interval_seconds: int = 5
    debug: bool = False


settings = Settings()
