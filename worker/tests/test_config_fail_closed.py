"""M02-S2B: worker settings refuse development defaults in production."""

import pytest
from bso_worker.config import Settings
from pydantic import ValidationError

OK = {"bso_env": "production", "database_url": "postgresql://app@db.internal:5432/bso",
      "s3_access_key": "prod-key", "s3_secret_key": "prod-secret-value", "debug": False}


def test_production_accepts_non_default_settings():
    assert Settings(**OK, _env_file=None).bso_env == "production"


@pytest.mark.parametrize("override", [
    {"database_url": "postgresql://bso:bso_dev@db:5432/bso"},
    {"database_url": "postgresql://bso:<password>@db:5432/bso"},
    {"s3_access_key": "bso_dev"},
    {"s3_secret_key": "bso_dev_secret"},
    {"debug": True},
])
def test_production_refuses_development_defaults(override):
    with pytest.raises(ValidationError):
        Settings(**{**OK, **override}, _env_file=None)


def test_environment_is_required(monkeypatch):
    monkeypatch.delenv("BSO_ENV", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
