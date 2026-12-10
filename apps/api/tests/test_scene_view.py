"""Area picture: only well-formed ids reach the picture service, and both sensors get one reflectance stretch."""
import asyncio

import httpx
import pytest

from bso import admission
from bso.modules.sceneview import router as view

AOI = {"type": "Polygon", "coordinates": [[[78.48, 22.0], [78.52, 22.0], [78.52, 22.04], [78.48, 22.04], [78.48, 22.0]]]}


def _service(monkeypatch: pytest.MonkeyPatch, seen: list[httpx.Request]) -> None:
    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.path.endswith("/search"):
            return httpx.Response(200, json={"features": [
                {"id": f"S2A_MSIL2A_20261208T052231_R062_{t}_20261208T101520", "properties": {"s2:processing_baseline": "05.13"}}
                for t in ("T43QHE", "T44QKK")]})
        return httpx.Response(200, content=b"png", headers={"content-type": "image/png"})

    real = httpx.AsyncClient
    monkeypatch.setattr(view.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handle), **kw))


async def _call(sensor: str, item_id: str):  # noqa: ANN202
    return await view.scene_view(view.SceneViewRequest(sensor=sensor, item_id=item_id, aoi=AOI))


async def test_sentinel_picks_the_same_tile_and_removes_the_baseline_offset(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    _service(monkeypatch, seen)
    out = await _call("sentinel2", "S2A_44QKK_20261208_0_L2A")
    assert out.body == b"png" and "_T44QKK_" in out.headers["x-source-item"]
    q = seen[-1].url.params
    assert "_T44QKK_" in q["item"] and q["rescale"] == "1000,4000"
    assert seen[-1].url.host == "planetarycomputer.microsoft.com"


async def test_landsat_uses_the_equivalent_reflectance_stretch(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    _service(monkeypatch, seen)
    await _call("landsat", "LC09_L2SP_144045_20261205_02_T1")
    assert len(seen) == 1 and seen[0].url.params["rescale"] == "7273,18182"


@pytest.mark.parametrize("sensor,item_id", [("landsat", "../../secrets"), ("landsat", "x&item=y"), ("sentinel2", "nope")])
async def test_other_ids_never_reach_the_service(monkeypatch: pytest.MonkeyPatch, sensor: str, item_id: str) -> None:
    seen: list[httpx.Request] = []
    _service(monkeypatch, seen)
    with pytest.raises(view.HTTPException) as e:
        await _call(sensor, item_id)
    assert e.value.status_code == 404 and seen == []


async def test_radar_uses_the_terrain_corrected_record_of_the_same_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []
    _service(monkeypatch, seen)
    out = await _call("sentinel1", "S1D_IW_GRDH_1SDV_20261208T003701_20261208T003726_005806_00B2E5")
    assert len(seen) == 1 and seen[0].url.params["collection"] == "sentinel-1-rtc"
    assert out.headers["x-source-item"] == "S1D_IW_GRDH_1SDV_20261208T003701_20261208T003726_005806_00B2E5_rtc"


async def test_an_oversized_answer_is_cut_off_while_it_is_being_read(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: list[int] = []

    async def endless():  # noqa: ANN202
        while True:
            sent.append(1)
            yield b"x" * 1_000_000

    real = httpx.AsyncClient
    monkeypatch.setattr(view.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(
        lambda _req: httpx.Response(200, content=endless(), headers={"content-type": "image/png"})), **kw))
    with pytest.raises(view.HTTPException) as e:
        await _call("landsat", "LC09_L2SP_144045_20261205_02_T1")
    assert e.value.status_code == 502 and len(sent) <= view.MAX_BYTES // 1_000_000 + 2


async def test_a_caller_who_cannot_get_a_slot_is_told_to_retry_not_queued_for_ever() -> None:
    gate = asyncio.Semaphore(1)
    async with admission.slot(gate):
        with pytest.raises(view.HTTPException) as e:
            async with admission.slot(gate, wait_s=0.01):
                pass
    assert e.value.status_code == 503
    async with admission.slot(gate, wait_s=0.01):  # released again
        pass
