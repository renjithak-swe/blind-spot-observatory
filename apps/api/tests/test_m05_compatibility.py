"""The compatibility rule itself (M05, T05, T33 cross-zone): pure, no database."""

from __future__ import annotations

from bso.modules.processing import compatibility as c

GRID = (10.0, 0.0, 600000.0, 0.0, -10.0, 1440000.0)


def ndvi(vid: str, **kw: object) -> c.ProductFacts:
    base = dict(version_id=vid, evidence_kind="DERIVED_PRODUCT", operation=("sentinel2_ndvi", "2.0.0"),
                profile="s2-l2a-ndvi-scl-strict/1", crs="EPSG:32643", transform=GRID, shape=(200, 250),
                aoi_version_id="aoi-1", acquired_at=f"2026-11-{ord(vid[0]) % 28 + 1:02d}", acquisition_key=f"key-{vid}")
    return c.ProductFacts(**{**base, **kw})  # type: ignore[arg-type]


def test_two_products_on_one_grid_may_be_subtracted() -> None:
    v = c.evaluate(ndvi("a"), ndvi("b"))
    assert v["quantitative"] == {"allowed": True, "reasons": []} and v["visual"]["allowed"]


def test_radar_and_optical_are_never_subtracted_but_stay_visually_comparable(monkeypatch) -> None:
    monkeypatch.setitem(c.QUANTITIES, ("sentinel1_sigma0", "1.0.0"), "Sentinel-1 VV backscatter (dB)")
    radar = ndvi("r", operation=("sentinel1_sigma0", "1.0.0"), profile="s1-grd/1")
    v = c.evaluate(ndvi("a"), radar)
    assert not v["quantitative"]["allowed"]
    assert any("different observable properties" in r for r in v["quantitative"]["reasons"])
    assert v["visual"] == c.VISUAL  # each with its own legend


def test_cross_zone_is_unavailable_not_reprojected() -> None:
    v = c.evaluate(ndvi("a"), ndvi("b", crs="EPSG:32644"))
    assert v["quantitative"]["reasons"] == ["different coordinate reference systems (EPSG:32643 vs EPSG:32644); "
                                            "reprojection is not available"]


def test_grid_area_method_and_kind_each_give_their_own_reason() -> None:
    assert c.evaluate(ndvi("a"), ndvi("b", shape=(201, 250)))["quantitative"]["reasons"] == [
        "different grids; resampling is not available"]
    assert c.evaluate(ndvi("a"), ndvi("b", aoi_version_id="aoi-2"))["quantitative"]["reasons"] == [
        "computed over different area versions"]
    assert c.evaluate(ndvi("a"), ndvi("b", operation=("sentinel2_ndvi", "1.0.0")))["quantitative"]["reasons"] == [
        "b (sentinel2_ndvi 1.0.0) is not a registered quantitative product"]
    preview = c.ProductFacts("p", "SOURCE_OBSERVATION")
    assert "not a computed quantity" in c.evaluate(ndvi("a"), preview)["quantitative"]["reasons"][0]


def test_products_of_one_acquisition_or_unknown_time_are_not_a_difference() -> None:
    same = c.evaluate(ndvi("a", acquired_at="t1", acquisition_key="k"), ndvi("b", acquired_at="t2", acquisition_key="k"))
    assert same["quantitative"]["reasons"] == ["both products come from the same acquisition"]
    unknown = c.evaluate(ndvi("a", acquired_at=None), ndvi("b", acquired_at="t2"))
    assert "cannot be told" in unknown["quantitative"]["reasons"][0]


def test_sentinel_and_landsat_ndvi_are_never_subtracted() -> None:
    v = c.evaluate(ndvi("a"), ndvi("l", operation=("landsat_ndvi", "1.0.0"), profile="landsat-c2-l2-ndvi-qa-strict/1"))
    assert not v["quantitative"]["allowed"]
    assert any("different observable properties" in r for r in v["quantitative"]["reasons"])
