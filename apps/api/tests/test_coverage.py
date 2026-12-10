"""Coverage of a scene set: class precedence, one pass counted once, a failed read is not "unobserved"."""
import numpy as np

from bso.modules.blindspots import coverage as cov

inside = np.ones((1, 4), bool)


def scene(sensor: str, key: str, observed: list[int], clear: list[int]) -> dict:
    return {"sensor": sensor, "pass": key, "item_id": key, "observed": np.array([observed], bool), "clear": np.array([clear], bool)}


def test_precedence_clear_then_radar_then_cloud_then_nothing() -> None:
    out = cov.combine(inside, [scene("sentinel2", "sentinel2|S2A|20261208", [1, 1, 1, 0], [1, 0, 0, 0]),
                               scene("sentinel1", "sentinel1|S1D|20261208", [1, 1, 0, 0], [1, 1, 0, 0])])
    assert list(out["codes"][0]) == [0, 1, 2, 4]
    assert out["class_share"] == {"clear": 0.25, "radar_only": 0.25, "obscured": 0.25, "not_assessed": 0.0, "not_observed": 0.25}


def test_two_tiles_of_one_pass_are_one_look() -> None:
    a = scene("sentinel2", "sentinel2|S2A|20261208", [1, 1, 0, 0], [1, 1, 0, 0])
    b = scene("sentinel2", "sentinel2|S2A|20261208", [0, 1, 1, 0], [0, 1, 1, 0])
    out = cov.combine(inside, [a, b])
    assert len(out["passes"]) == 1 and out["clear_looks_share"] == {"0": 0.25, "1": 0.75, "2+": 0.0}
    assert out["passes"][0]["date"] == "2026-12-08"


def test_a_scene_that_could_not_be_read_is_not_assessed_never_unobserved() -> None:
    out = cov.combine(inside, [scene("sentinel2", "k|S2A|20261208", [1, 0, 0, 0], [1, 0, 0, 0]),
                               {"sensor": "landsat", "pass": "x", "item_id": "x", "observed": None, "clear": None}])
    assert out["class_share"]["not_assessed"] == 0.75 and out["class_share"]["not_observed"] == 0.0


def test_masks_follow_the_shared_quality_rules() -> None:
    mask = np.array([255, 255, 255, 0])
    observed, clear = cov.looks("sentinel2", np.array([4, 9, 3, 4]), mask)
    assert list(observed) == [True, True, True, False] and list(clear) == [True, False, False, False]
    observed, clear = cov.looks("landsat", np.array([1 << 6, 1 << 3, 1, 1 << 6]), mask)  # clear, cloud, fill
    assert list(observed) == [True, True, False, False] and list(clear) == [True, False, False, False]


def test_pass_keys_come_only_from_well_formed_ids() -> None:
    assert cov.pass_key("sentinel2", "S2A_T43PFN_20261208T052846_L2A") == "sentinel2|S2A|20261208"
    assert cov.pass_key("landsat", "LC09_L2SP_144052_20261205_02_T1") == "landsat|LC09|20261205"
    assert cov.pass_key("landsat", "../x") is None
