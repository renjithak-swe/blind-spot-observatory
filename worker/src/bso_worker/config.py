from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # asyncpg uses postgresql:// (not postgresql+asyncpg://)
    database_url: str = "postgresql://bso:bso_dev@localhost:5432/bso"
    poll_interval_seconds: int = 5
    debug: bool = False

    # S3 / MinIO
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "bso_dev"
    s3_secret_key: str = "bso_dev_secret"
    s3_bucket: str = "bso-products"
    s3_region: str = "us-east-1"

    # COG download: comma-separated allowed hostnames for SSRF guard
    allowed_asset_hosts: str = "cdn.dataspace.copernicus.eu,zipper.dataspace.copernicus.eu"


settings = Settings()
