"""Landsat is configured on Earth Search with its own temporal policy; the config stays valid."""
from pathlib import Path

from bso.modules.blindspots import temporal
from bso.modules.catalogue.providers import load_providers


def test_landsat_collection_is_configured_and_has_a_revisit_policy() -> None:
    cfg = load_providers(Path(__file__).parents[1] / "providers.toml")
    coll = cfg.get("earth_search").collection("landsat_c2_l2")
    assert coll.id == "landsat-c2-l2" and coll.product_family == "landsat-c2-l2"
    assert temporal.POLICIES["landsat-c2-l2"]["nominal_revisit_days"] == 8.0
    assert cfg.get("earth_search").collection("sentinel2_l2a_collection1").product_family == "sentinel-2-l2a"  # unchanged


def test_radar_collection_is_configured_and_has_a_revisit_policy() -> None:
    cfg = load_providers(Path(__file__).parents[1] / "providers.toml")
    coll = cfg.get("earth_search").collection("sentinel_1_grd")
    assert coll.id == "sentinel-1-grd" and temporal.POLICIES[coll.product_family]["nominal_revisit_days"] == 12.0
