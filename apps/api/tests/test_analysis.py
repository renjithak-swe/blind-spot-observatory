"""Findings come from numbers: pair verdicts follow the product rule, and nothing is claimed without them."""
import numpy as np
import pytest

from bso.modules.blindspots import analysis
from bso.modules.blindspots import coverage as cov

inside = np.ones((1, 4), bool)


def scene(sensor: str, item: str, day: str, clear: list[int], observed: list[int] | None = None) -> dict:
    sat = item[:4] if sensor == "landsat" else item[:3]
    return {"sensor": sensor, "pass": f"{sensor}|{sat}|{day}", "item_id": item,
            "observed": np.array([observed or [1, 1, 1, 1]], bool), "clear": np.array([clear], bool)}


def run(*scenes: dict) -> tuple[dict, list, list]:
    out = cov.combine(inside, list(scenes))
    pairs = analysis.pairs(out["passes"], out["pass_clear"], inside)
    return out, pairs, analysis.findings(out, out["passes"], pairs)


S2A = "S2A_T43PFN_20261201T052846_L2A"
S2B = "S2C_T43PFN_20261206T053511_L2A"
S2C = "S2C_T43PEP_20261206T053511_L2A"
L9 = "LC09_L2SP_144052_20261205_02_T1"
S1 = "S1D_IW_GRDH_1SDV_20261208T003956_20261208T004021_005806_00B2E5"


def test_same_sensor_and_tile_can_be_subtracted_and_common_clear_area_is_reported() -> None:
    _, pairs, found = run(scene("sentinel2", S2A, "20261201", [1, 1, 1, 0]), scene("sentinel2", S2B, "20261206", [1, 1, 0, 0]))
    assert pairs[0]["can_subtract"] and pairs[0]["common_clear_share"] == 0.5
    assert any(f["title"] == "Before-and-after comparison" and f["kind"] == "insight" for f in found)


def test_other_tile_other_sensor_and_radar_are_refused_with_the_reason() -> None:
    clear = [1, 1, 1, 1]
    _, other_tile, _ = run(scene("sentinel2", S2A, "20261201", clear), scene("sentinel2", S2C, "20261206", clear))
    assert not other_tile[0]["can_subtract"] and "grids" in other_tile[0]["reasons"][0]
    _, mixed, _ = run(scene("sentinel2", S2A, "20261201", clear), scene("landsat", L9, "20261205", clear))
    assert not mixed[0]["can_subtract"] and "different observable properties" in mixed[0]["reasons"][0]
    _, radar, _ = run(scene("sentinel2", S2A, "20261201", clear), scene("sentinel1", S1, "20261208", clear))
    assert not radar[0]["can_subtract"] and radar[0]["common_clear_share"] is None


def test_a_cloudy_set_names_its_blind_spots_and_suggests_what_to_try() -> None:
    _, _, found = run(scene("sentinel2", S2A, "20261201", [0, 0, 0, 0]), scene("sentinel1", S1, "20261208", [1, 1, 1, 1]))
    titles = {f["title"] for f in found}
    assert {"Hidden from every optical scene", "Change cannot be judged", "Find a clearer date"} <= titles
    assert "Add a radar scene" not in titles  # radar is already there
    assert all(f["rule"] for f in found) and all(f["epistemic_class"] == "INFERRED" for f in found if f["kind"] != "next")


def test_earth_search_ids_without_a_t_still_tell_tiles_apart() -> None:
    _, pairs, _ = run(scene("sentinel2", "S2B_43PFN_20261201_0_L2A", "20261201", [1, 1, 1, 1]),
                      scene("sentinel2", "S2B_43PEP_20261206_0_L2A", "20261206", [1, 1, 1, 1]))
    assert not pairs[0]["can_subtract"]


def test_common_clear_area_is_per_tile_never_a_union_of_tiles() -> None:
    two = [scene("sentinel2", "S2A_T43PFN_20261201T052846_L2A", "20261201", [1, 1, 0, 0]),
           scene("sentinel2", "S2A_T43PEP_20261201T052846_L2A", "20261201", [0, 0, 1, 1]),
           scene("sentinel2", "S2A_T43PFN_20261206T052846_L2A", "20261206", [1, 1, 0, 0]),
           scene("sentinel2", "S2A_T43PEP_20261206T052846_L2A", "20261206", [0, 0, 1, 1])]
    _, pairs, _ = run(*two)
    assert pairs[0]["common_clear_share"] == 0.5


def test_an_unread_scene_is_named_and_qualifies_every_finding() -> None:
    unread = {"sensor": "sentinel2", "pass": "x", "item_id": "x", "observed": None, "clear": None}
    out = cov.combine(inside, [scene("sentinel2", S2A, "20261201", [0, 0, 0, 0]), unread])
    found = analysis.findings(out, out["passes"], [], 1)
    assert any(f["title"] == "Not read" for f in found)
    assert all(f["text"].endswith("only the scenes that could be read.") for f in found if f["kind"] != "next" and f["title"] != "Not read")


def test_radar_that_saw_nothing_is_not_reported_as_coverage_and_radar_pairs_say_why() -> None:
    _, _, found = run(scene("sentinel2", S2A, "20261201", [0, 0, 0, 0]), scene("sentinel1", S1, "20261208", [0, 0, 0, 0], [0, 0, 0, 0]))
    assert not any(f["title"] == "Radar looked through cloud" for f in found) and any(f["title"] == "Add a radar scene" for f in found)
    _, pairs, _ = run(scene("sentinel1", S1, "20261208", [1, 1, 1, 1]), scene("sentinel1", S1.replace("S1D", "S1C"), "20261201", [1, 1, 1, 1]))
    assert pairs[0]["reasons"] == ["no radar measurement is computed here"]


@pytest.mark.parametrize("sensor,item_id,expected", [
    ("sentinel2", "S2B_43PFN_20261201_0_L2A", "43PFN"),
    ("sentinel2", "S2A_MSIL2A_20261208T052231_N0511_R062_T43PFN_20261208T101520", "43PFN"),
    ("landsat", "LC09_L2SP_145052_20261121_02_T1", "145052"),
])
def test_the_tile_is_read_from_every_id_form(sensor: str, item_id: str, expected: str) -> None:
    assert analysis.tile(sensor, item_id) == expected


def test_two_earth_search_dates_on_one_tile_can_be_subtracted() -> None:
    _, pairs, _ = run(scene("sentinel2", "S2B_43PFN_20261201_0_L2A", "20261201", [1, 1, 1, 1]),
                      scene("sentinel2", "S2B_43PFN_20261206_0_L2A", "20261206", [1, 1, 1, 1]))
    assert pairs[0]["can_subtract"]


def test_unanswered_properties_come_from_the_registry() -> None:
    keys = {u["property"] for u in analysis.unanswered({"sentinel2", "sentinel1"})}
    assert {"water_quality", "biodiversity", "rainfall", "lived_experience"} <= keys and "vegetation_condition" not in keys
    assert "vegetation_condition" in {u["property"] for u in analysis.unanswered({"sentinel1"})}
