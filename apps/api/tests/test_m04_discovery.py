"""M04-S1 discovery honesty (T02): bounded multi-page reads, provider links held to the configured
host, a cloud filter that is never silently dropped, distinct outcomes, no fallback provider.
Items come from the live trace recorded 2026-12-09; only the HTTP layer under pystac-client is
faked (no network)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from bso import admission
from bso.main import app
from httpx import ASGITransport, AsyncClient
from pystac_client.exceptions import APIError
from pystac_client.stac_api_io import StacApiIO
from requests.exceptions import ReadTimeout

EP = "https://earth-search.aws.element84.com/v1"
LIVE = json.loads((Path(__file__).parent / "fixtures/stac/live_20261209_earth_search_search.json").read_text())
AOI = {"type": "Polygon", "coordinates": [[[77.655, 12.925], [77.68, 12.925], [77.68, 12.945], [77.655, 12.945], [77.655, 12.925]]]}
BODY = {"provider": "earth_search", "collection": "sentinel2_l2a_collection1", "aoi": AOI,
        "datetime": {"start": "2026-11-15T00:00:00Z", "end": "2026-11-30T23:59:59Z"}}
CORE = ["https://api.stacspec.org/v1.0.0/core", "https://api.stacspec.org/v1.0.0/item-search"]
FILTER = ["https://api.stacspec.org/v1.0.0-rc.2/item-search#filter", "http://www.opengis.net/spec/cql2/1.0/conf/cql2-json"]
QUERY = ["https://api.stacspec.org/v1.0.0/item-search#query"]  # what Earth Search advertises (live, 2026-12-09)


def _items(n: int) -> list[dict[str, Any]]:
    out = []
    for i in range(n):
        f = copy.deepcopy(LIVE["features"][i % len(LIVE["features"])])
        f["id"] = f"{f['id']}-{i}"
        out.append(f)
    return out


class FakeProvider:
    def __init__(self, items: list[dict[str, Any]], page: int, conforms: list[str], next_host: str = EP) -> None:
        self.items, self.page, self.conforms, self.next_host = items, page, conforms, next_host
        self.calls: list[tuple[str, dict[str, Any] | None]] = []
        self.fail_with: Exception | None = None  # raised on the first search request only

    def request(self, io: StacApiIO, href: str, method: str | None = None, headers: Any = None,
                parameters: dict[str, Any] | None = None) -> str:
        self.calls.append((href, parameters))
        if href.rstrip("/") == EP:
            return json.dumps({"type": "Catalog", "id": "es", "description": "x", "stac_version": "1.0.0",
                               "conformsTo": self.conforms,
                               "links": [{"rel": "search", "href": EP + "/search", "type": "application/geo+json", "method": "POST"},
                                         {"rel": "self", "href": EP}]})
        if href.rstrip("/").endswith("/collections/sentinel-2-c1-l2a"):
            return json.dumps({"type": "Collection", "id": "sentinel-2-c1-l2a", "stac_version": "1.0.0", "description": "x",
                               "license": "proprietary", "extent": {"spatial": {"bbox": [[-180, -90, 180, 90]]},
                                                                    "temporal": {"interval": [[None, None]]}},
                               "links": [{"rel": "license", "href": "https://sentinel.esa.int/legal"}]})
        if self.fail_with is not None:
            exc, self.fail_with = self.fail_with, None
            raise exc
        start = int((parameters or {}).get("next", 0))
        chunk = self.items[start:start + self.page]
        links = []
        if start + self.page < len(self.items):
            links.append({"rel": "next", "href": f"https://{self.next_host.split('://')[-1].split('/')[0]}/v1/search",
                          "method": "POST", "body": {"next": start + self.page}, "merge": True})
        return json.dumps({"type": "FeatureCollection", "features": chunk, "numberMatched": len(self.items), "links": links})


@pytest.fixture
def provider(monkeypatch: pytest.MonkeyPatch) -> Any:
    def install(items: list[dict[str, Any]], page: int = 2, conforms: list[str] | None = None, next_host: str = EP) -> FakeProvider:
        fake = FakeProvider(items, page, conforms if conforms is not None else CORE + FILTER, next_host)
        monkeypatch.setattr(StacApiIO, "request", lambda io, href, method=None, headers=None, parameters=None:
                            fake.request(io, href, method, headers, parameters))
        return fake
    admission.reset()
    return install


async def _search(**extra: Any) -> Any:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.post("/api/v1/discovery/search", json={**BODY, **extra})


async def test_pages_are_followed_up_to_the_cap_and_completeness_is_reported(provider: Any) -> None:
    fake = provider(_items(6), page=2)
    r = (await _search(maxItems=5)).json()
    assert r["total_returned"] == 5 and r["total_matched"] == 6
    assert r["truncated"] is True and r["outcome"] == "truncated"
    assert sum(1 for href, _ in fake.calls if href.endswith("/search")) == 3  # three pages, no more
    r = (await _search(maxItems=50)).json()
    assert (r["total_returned"], r["truncated"], r["outcome"]) == (6, False, "complete")


async def test_a_next_link_to_another_host_is_refused(provider: Any) -> None:
    provider(_items(6), page=2, next_host="https://evil.example")
    r = await _search(maxItems=50)
    assert r.status_code == 502 and r.json()["detail"]["error"] == "provider_error"
    assert "evil.example" in r.json()["detail"]["message"]


async def test_cloud_filter_by_provider_is_reported(provider: Any) -> None:
    fake = provider(_items(4))
    r = (await _search(filters={"maximumSceneCloudCover": 20})).json()
    assert r["cloud_filter"] == "provider" and r["total_matched"] == 4
    assert fake.calls[-1][1]["filter"]["args"][1] == 20


async def test_the_query_extension_is_used_when_cql2_is_not_offered(provider: Any) -> None:
    fake = provider(_items(4), conforms=CORE + QUERY)
    r = (await _search(filters={"maximumSceneCloudCover": 20})).json()
    assert r["cloud_filter"] == "provider" and r["total_matched"] == 4
    assert fake.calls[-1][1]["query"] == {"eo:cloud_cover": {"lte": 20}}


async def test_without_cql2_the_filter_is_applied_locally_and_the_total_becomes_unknown(provider: Any) -> None:
    provider(_items(4), page=10, conforms=CORE)
    r = (await _search(filters={"maximumSceneCloudCover": 20})).json()
    assert r["cloud_filter"] == "local"
    assert all(i["scene_cloud_cover"]["value"] <= 20 for i in r["items"]) and r["total_returned"] == 2  # live values 62, 99, 0.0001, 5.9
    assert r["total_matched"] is None  # the provider's total counted unfiltered items


async def test_a_rejected_filter_is_retried_once_without_it(provider: Any) -> None:
    fake = provider(_items(4), page=10)
    fake.fail_with = APIError("filter not supported")
    r = (await _search(filters={"maximumSceneCloudCover": 20})).json()
    assert r["cloud_filter"] == "local" and r["total_matched"] is None and r["total_returned"] == 2


async def test_a_timeout_is_never_retried_without_the_filter(provider: Any) -> None:
    fake = provider(_items(4), page=10)
    fake.fail_with = ReadTimeout("slow")
    r = await _search(filters={"maximumSceneCloudCover": 20})
    assert r.status_code == 504 and r.json()["detail"]["error"] == "provider_timeout"
    assert sum(1 for href, _ in fake.calls if href.endswith("/search")) == 1


async def test_outcomes_are_distinct_and_no_other_provider_is_tried(provider: Any) -> None:
    fake = provider([])
    r = (await _search()).json()
    assert (r["outcome"], r["total_returned"], r["truncated"]) == ("no_matches", 0, False)
    r = await _search(provider="nowhere")
    assert r.status_code == 422 and r.json()["detail"]["error"] == "provider_not_configured"
    r = await _search(collection="landsat")
    assert r.status_code == 422 and r.json()["detail"]["error"] == "collection_not_supported"
    assert {href.split("/")[2] for href, _ in fake.calls} == {"earth-search.aws.element84.com"}


# --- T03: acquisition identity, from the live trace of both catalogues (2026-12-09) ---

COP = json.loads((Path(__file__).parent / "fixtures/stac/live_20261209_copernicus_search.json").read_text())


def test_the_same_acquisition_has_one_key_across_providers_and_baselines() -> None:
    from bso.modules.catalogue.domain import acquisition_key

    es = [acquisition_key(f["properties"]) for f in LIVE["features"]]
    cdse = [acquisition_key(f["properties"]) for f in COP["features"]]
    assert None not in es and len(set(es)) == 4
    assert set(es) == set(cdse)  # different item ids and datetimes, same four acquisitions
    reprocessed = {**LIVE["features"][0]["properties"], "s2:datatake_id": "GS2B_20261128T051149_050810_N05.11"}
    assert acquisition_key(reprocessed) == es[0]  # baseline is a product difference, not identity


def test_a_missing_identity_part_gives_no_key_rather_than_a_merge() -> None:
    from bso.modules.catalogue.domain import acquisition_key

    for k in ("platform", "grid:code", "s2:datatake_id"):
        props = dict(LIVE["features"][0]["properties"])
        props.pop(k)
        assert acquisition_key(props) is None


async def test_duplicates_are_grouped_not_merged(provider: Any) -> None:
    dup = copy.deepcopy(LIVE["features"][0])
    dup["id"] = "S2B_T43PGQ_20261128T051710_L2A_reprocessed"
    dup["properties"]["s2:datatake_id"] = "GS2B_20261128T051149_050810_N05.11"
    nokey = copy.deepcopy(LIVE["features"][1])
    nokey["id"] = "no-datatake"
    del nokey["properties"]["s2:datatake_id"]
    provider([*LIVE["features"], dup, nokey], page=10)
    r = (await _search()).json()
    assert r["total_returned"] == 6  # every product kept
    assert (r["distinct_acquisitions"], r["unknown_identity"]) == (4, 1)
    keys = {i["provider_item_id"]: i["acquisition_key"] for i in r["items"]}
    assert keys[dup["id"]] == keys[LIVE["features"][0]["id"]] and keys["no-datatake"] is None



# --- M04-S4 Sensor Passport: licence, baseline, identity, representation (live-trace items) ---

def test_passport_reports_licence_baseline_identity_and_representation() -> None:
    from bso.modules.evidence.passport import build_passport

    lic = {"status": "REPORTED", "identifier": "proprietary",
           "url": "https://sentinel.esa.int/documents/247904/690755/Sentinel_Data_Legal_Notice", "retrieved_at": "t"}
    common = {"version_id": "v", "evidence_id": "e", "version_number": 1, "platform": None, "instrument": None,
              "acquisition_start": None, "footprint": None, "source_properties": {}, "snapshot_id": "s",
              "snapshot_checksum": "c", "retrieved_at": "t"}
    es = build_passport(**common, item_dict=LIVE["features"][0], licence=lic, acquisition_key="k")
    assert es["licence"]["identifier"]["value"] == "proprietary" and es["licence"]["url"]["status"] == "REPORTED"
    assert es["processingBaseline"] == {"value": "05.13", "status": "REPORTED", "source": "REPORTED"}
    red = next(b for b in es["bands"] if b["assetKey"] == "red")["representation"]
    assert (red["scale"]["value"], red["offset"]["value"], red["nodata"]["value"]) == (0.0001, -0.1, 0)

    cdse = build_passport(**common, item_dict=COP["features"][0])  # registered before licence snapshots
    assert cdse["licence"]["identifier"]["status"] == "UNKNOWN" and cdse["licence"]["note"]
    assert cdse["processingBaseline"]["value"] == "05.13" and cdse["acquisitionKey"]["status"] == "UNKNOWN"
    b04 = next(b for b in cdse["bands"] if b["assetKey"] == "B04_10m")["representation"]
    assert (b04["scale"]["value"], b04["offset"]["value"]) == (0.0001, -0.1)  # asset-level raster:* on CDSE
    stripped = copy.deepcopy(COP["features"][0])
    stripped["assets"]["B04_10m"].pop("raster:offset")
    b04 = next(b for b in build_passport(**common, item_dict=stripped)["bands"] if b["assetKey"] == "B04_10m")
    assert b04["representation"]["offset"] == {"value": None, "status": "UNKNOWN", "source": "REPORTED"}  # never 0



async def test_collection_licence_is_reported_or_unknown_with_a_reason(provider: Any) -> None:
    from bso.config import settings
    from bso.modules.catalogue.providers import load_providers
    from bso.modules.catalogue.stac_adapter import StacCatalogueProvider
    cfg = load_providers(settings.providers_config_path).get("earth_search")
    fake = provider([])
    lic = await StacCatalogueProvider("earth_search", cfg).collection_licence("sentinel2_l2a_collection1")
    assert (lic["status"], lic["identifier"], lic["url"]) == ("REPORTED", "proprietary", "https://sentinel.esa.int/legal")
    fake.fail_with = ReadTimeout("slow")
    fake.request = (lambda orig: lambda io, href, *a: (_ for _ in ()).throw(ReadTimeout("slow"))
                    if "collections" in href else orig(io, href, *a))(fake.request)
    lic = await StacCatalogueProvider("earth_search", cfg).collection_licence("sentinel2_l2a_collection1")
    assert lic["status"] == "UNKNOWN" and lic["reason"] and "identifier" not in lic


def test_passport_contract_fixture_is_what_the_api_builds() -> None:
    """The web passport e2e renders tests/fixtures/passport_contract.json. If build_passport's shape
    changes, this fails and the fixture (and so the UI test) must change with it: the UI and API
    drifted apart once (D-M04-5)."""
    from bso.modules.evidence.passport import build_passport

    want = json.loads((Path(__file__).parent / "fixtures/passport_contract.json").read_text())
    got = build_passport(version_id=want["evidenceVersionId"], evidence_id=want["evidenceId"], version_number=1,
                         platform="sentinel-2c", instrument=None, acquisition_start=want["acquisition"]["acquisitionDatetime"]["value"],
                         footprint=None, source_properties={}, snapshot_id=want["provenance"]["snapshotId"],
                         snapshot_checksum=want["provenance"]["snapshotChecksum"], retrieved_at=want["provenance"]["retrievedAt"],
                         item_dict=LIVE["features"][2], acquisition_key=want["acquisitionKey"]["value"],
                         licence={"status": "REPORTED", "identifier": want["licence"]["identifier"]["value"],
                                  "url": want["licence"]["url"]["value"], "retrieved_at": want["licence"]["retrievedAt"]})
    assert json.loads(json.dumps(got)) == want


# --- Screen 03-04: candidate Sensor Passport, live and unregistered (D-VS-1 slice C) ---

async def test_candidate_passport_is_live_and_says_it_is_not_registered(provider: Any) -> None:
    items = _items(2)
    provider(items, page=10)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/api/v1/discovery/passport", json={
            "provider": "earth_search", "collection": "sentinel2_l2a_collection1", "item_id": items[0]["id"]})
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["evidenceVersionId"] is None and p["provenance"]["registered"] is False
        assert p["provenance"]["snapshotId"] is None  # never an invented id
        assert p["acquisition"]["platform"]["value"] and p["bands"]
        assert p["quality"]["sceneCloudCoverPercent"]["status"] in ("REPORTED", "UNKNOWN")
        r = await c.post("/api/v1/discovery/passport", json={
            "provider": "earth_search", "collection": "nope", "item_id": "x"})
        assert r.status_code == 422
