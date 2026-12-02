"""Provider configuration models and loader.

Loaded once at startup from providers.toml (tomllib, stdlib 3.12).
No provider URL or collection id may appear in domain or processing code.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from pydantic import BaseModel, field_validator


class CollectionConfig(BaseModel):
    id: str
    product_family: str


class AccessConfig(BaseModel):
    discovery: str = "public"
    assets: str = "verify_per_asset"


class ProviderConfig(BaseModel):
    endpoint: str
    enabled: bool = True
    timeout_seconds: int = 30
    max_items: int = 100
    asset_hosts: list[str] = []
    access: AccessConfig = AccessConfig()
    collections: dict[str, CollectionConfig] = {}

    @field_validator("endpoint")
    @classmethod
    def endpoint_must_be_https(cls, v: str) -> str:
        if not v.startswith("https://"):
            raise ValueError(f"provider endpoint must use https: {v!r}")
        return v.rstrip("/")

    def collection(self, bso_key: str) -> CollectionConfig:
        try:
            return self.collections[bso_key]
        except KeyError:
            raise ValueError(
                f"Unknown collection key {bso_key!r} for provider. "
                f"Available: {list(self.collections)}"
            )


class ProvidersConfig(BaseModel):
    providers: dict[str, ProviderConfig]

    def get(self, provider_id: str) -> ProviderConfig:
        cfg = self.providers.get(provider_id)
        if cfg is None:
            raise ValueError(
                f"Unknown provider {provider_id!r}. "
                f"Available: {list(self.providers)}"
            )
        if not cfg.enabled:
            raise ValueError(f"Provider {provider_id!r} is disabled.")
        return cfg


def load_providers(path: Path) -> ProvidersConfig:
    """Load and validate providers.toml. Raises on missing file or invalid config."""
    with path.open("rb") as fh:
        raw = tomllib.load(fh)
    return ProvidersConfig.model_validate(raw)
