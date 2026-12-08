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
