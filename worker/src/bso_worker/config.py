from typing import Literal

from pydantic import model_validator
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
    # Matches apps/api/providers.toml asset_hosts: the hosts whose band COGs may be fetched.
    allowed_asset_hosts: str = "e84-earth-search-sentinel-data.s3.us-west-2.amazonaws.com,zipper.dataspace.copernicus.eu,planetarycomputer.microsoft.com,landsateuwest.blob.core.windows.net"

    # Job execution (M02-S5). Scratch holds downloads and outputs: on a volume, not tmpfs, so it
    # does not count against container memory. The child's address-space limit stays below the
    # container's mem_limit (2 GiB) so RLIMIT_AS, not the OOM killer, ends a runaway operation.
    work_dir: str | None = None
    job_memory_bytes: int = 1536 * 1024 * 1024
    max_download_bytes: int = 400 * 1024 * 1024
    # Required, no default: a deployment must name itself (M02-S2B, as in the API).
    bso_env: Literal["development", "test", "production"]

    @model_validator(mode="after")
    def _fail_closed(self) -> "Settings":
        if self.bso_env == "production":
            if "bso_dev" in self.database_url or "localhost" in self.database_url or "<" in self.database_url:
                raise ValueError("DATABASE_URL is the development default; refused in production")
            if self.s3_access_key == "bso_dev" or self.s3_secret_key == "bso_dev_secret":
                raise ValueError("S3 credentials are the development defaults; refused in production")
            if self.debug:
                raise ValueError("DEBUG is refused in production")
        return self


settings = Settings()  # type: ignore[call-arg]  # required fields come from the environment
