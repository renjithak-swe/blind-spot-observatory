"""M04-S3: AOI window reads through the pinned range reader give exactly the pixels of the local
whole-file path; the byte budget, ETag pinning and redirect checks hold. A real tiled GeoTIFF is
served from memory through httpx.MockTransport (no network)."""

from __future__ import annotations

import io
from contextlib import contextmanager
from typing import Any

import httpx
import numpy as np
import pytest
import rasterio
import rasterio.errors
from bso_worker.assets import DownloadError
from bso_worker.rangefile import RangeReader, opener_for
from rasterio.transform import from_origin
from rasterio.windows import Window


@pytest.fixture(autouse=True)
def _public_dns(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))])


HOST = "data.example"
URL = f"https://{HOST}/B04.tif"


def _cog() -> bytes:
    rng = np.random.default_rng(7)
    arr = rng.integers(0, 10000, size=(2048, 2048), dtype=np.uint16)
    buf = io.BytesIO()
    with rasterio.MemoryFile() as mf:
        with mf.open(driver="GTiff", width=2048, height=2048, count=1, dtype="uint16", crs="EPSG:32643",
                     transform=from_origin(600000, 1450000, 10, 10), tiled=True, blockxsize=256,
                     blockysize=256, compress="deflate") as ds:
            ds.write(arr, 1)
        buf.write(mf.read())
    return buf.getvalue()


DATA = _cog()


def _server(data: bytes = DATA, etags: list[str] | None = None, redirect_to: str | None = None) -> tuple[httpx.Client, list[Any]]:
    seen: list[Any] = []
    tags = etags or ['"v1"']

    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if redirect_to and req.url.path == "/B04.tif":
            return httpx.Response(302, headers={"location": redirect_to})
        etag = tags[min(len(seen) - 1, len(tags) - 1)]
        if req.headers.get("if-match") not in (None, etag):
            return httpx.Response(412)
        start, end = (int(x) for x in req.headers["range"].removeprefix("bytes=").split("-"))
        end = min(end, len(data) - 1)
        return httpx.Response(206, content=data[start:end + 1], headers={
            "content-range": f"bytes {start}-{end}/{len(data)}", "etag": etag})
    return httpx.Client(transport=httpx.MockTransport(handle)), seen


@contextmanager
def _reader(*a: Any, **k: Any) -> Any:
    r = RangeReader(*a, **k)
    try:
        yield r
    finally:
        r.dispose()


def _window_via_reader(reader: RangeReader, win: Window) -> np.ndarray:
    with rasterio.open(URL, driver="GTiff", opener=opener_for(reader, URL)) as ds:
        return ds.read(1, window=win)


def test_window_pixels_equal_the_whole_file_path_and_read_far_less() -> None:
    win = Window(700, 900, 274, 224)  # the D-F-12 AOI size
    with rasterio.MemoryFile(DATA) as mf, mf.open() as ds:
        expected = ds.read(1, window=win)
    client, _ = _server()
    with _reader(URL, [HOST], max_bytes=len(DATA), client=client) as r:
        got = _window_via_reader(r, win)
        assert np.array_equal(got, expected)
        assert r.bytes_read < len(DATA) / 3
        assert r.identity()["etag"] == '"v1"' and r.identity()["size"] == len(DATA)


def test_byte_budget_stops_the_read() -> None:
    client, _ = _server()
    with _reader(URL, [HOST], max_bytes=300_000, client=client) as r, pytest.raises(rasterio.errors.RasterioError):
        _window_via_reader(r, Window(0, 0, 2048, 2048))
    assert isinstance(r.failure, DownloadError) and "exceeded" in str(r.failure)


def test_ranges_are_pinned_to_the_first_etag() -> None:
    client, seen = _server(etags=['"v1"', '"v2"'])  # the object is replaced after the first request
    with _reader(URL, [HOST], max_bytes=len(DATA), client=client) as r, pytest.raises(DownloadError, match="changed"):
        r.seek(BLOCK_2 := 600_000)
        r.read(10)
    assert seen[-1].headers["if-match"] == '"v1"' and BLOCK_2


def test_redirect_off_the_allowlist_is_refused_and_no_etag_is_refused() -> None:
    client, _ = _server(redirect_to="https://evil.example/x.tif")
    with pytest.raises(DownloadError):
        RangeReader(URL, [HOST], max_bytes=len(DATA), client=client)

    def no_etag(req: httpx.Request) -> httpx.Response:
        return httpx.Response(206, content=b"x", headers={"content-range": f"bytes 0-0/{len(DATA)}"})
    with pytest.raises(DownloadError, match="ETag"):
        RangeReader(URL, [HOST], max_bytes=len(DATA), client=httpx.Client(transport=httpx.MockTransport(no_etag)))


def test_disallowed_host_is_refused_before_any_request() -> None:
    client, seen = _server()
    with pytest.raises(DownloadError):
        RangeReader("https://other.example/B04.tif", [HOST], max_bytes=1, client=client)
    assert seen == []


def test_sidecar_probes_get_no_request() -> None:
    client, seen = _server()
    with _reader(URL, [HOST], max_bytes=len(DATA), client=client) as r:
        op = opener_for(r, URL)
        with pytest.raises(FileNotFoundError):
            op(URL + ".ovr", "rb")
    assert len(seen) == 1  # only the initial range probe


def _served_bands(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> dict[str, str]:
    from test_m02_s5_ndvi_op import _band

    files = {"/B08.tif": _band(tmp_path / "nir.tif", 4000).read_bytes(),
             "/B04.tif": _band(tmp_path / "red.tif", 2000).read_bytes()}

    def handle(req: httpx.Request) -> httpx.Response:
        data = files[req.url.path]
        start, end = (int(x) for x in req.headers["range"].removeprefix("bytes=").split("-"))
        end = min(end, len(data) - 1)
        return httpx.Response(206, content=data[start:end + 1], headers={
            "content-range": f"bytes {start}-{end}/{len(data)}", "etag": f'"{req.url.path}"'})
    monkeypatch.setattr("bso_worker.rangefile.pinned_sync_client",
                        lambda timeout: httpx.Client(transport=httpx.MockTransport(handle)))
    return {"nir": f"https://{HOST}/B08.tif", "red": f"https://{HOST}/B04.tif"}


def test_the_ndvi_op_reads_through_the_reader_and_records_object_versions(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    from bso_worker.ops import sentinel2_ndvi

    assets = _served_bands(monkeypatch, tmp_path)
    spec = {"inputs": [{"version_id": "v", "processing_baseline": "05.10", "assets": assets}],
            "allowed_hosts": [HOST], "max_download_bytes": 1 << 20, "aoi": None}
    res = sentinel2_ndvi(spec, tmp_path)
    nir = next(d for d in res["input_details"] if d["band"] == "nir")
    assert nir["href"] == assets["nir"] and nir["etag"] == '"/B08.tif"' and nir["bytes_read"] > 0
    assert nir["digest"] is None and "not a verified content digest" in nir["identity_limitation"]
    with rasterio.open(tmp_path / res["path"]) as out:
        assert np.allclose(out.read(1)[1, 1], (0.3 - 0.1) / (0.3 + 0.1))  # baseline >= 4: offset -1000 applied


def test_the_ndvi_op_maps_a_budget_overrun_to_a_download_failure(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    from bso_worker.errors import OperationError
    from bso_worker.ops import sentinel2_ndvi

    assets = _served_bands(monkeypatch, tmp_path)
    spec = {"inputs": [{"version_id": "v", "processing_baseline": "05.10", "assets": assets}],
            "allowed_hosts": [HOST], "max_download_bytes": 200, "aoi": None}
    with pytest.raises(OperationError) as err:
        sentinel2_ndvi(spec, tmp_path)
    assert err.value.code == "INPUT_DOWNLOAD_FAILED" and "exceeded" in str(err.value) and not err.value.retryable


def test_a_server_ignoring_range_is_refused_before_its_body_is_read() -> None:
    streamed: list[int] = []

    def whole(req: httpx.Request) -> httpx.Response:
        def body():  # a generator: counts what the reader actually pulls
            for i in range(0, len(DATA), 65536):
                streamed.append(1)
                yield DATA[i:i + 65536]
        return httpx.Response(200, content=body(), headers={"etag": '"v1"'})
    with pytest.raises(DownloadError, match="expected 206"):
        RangeReader(URL, [HOST], max_bytes=len(DATA), client=httpx.Client(transport=httpx.MockTransport(whole)))
    assert streamed == []


def test_an_oversized_partial_response_is_cut_off() -> None:
    def too_much(req: httpx.Request) -> httpx.Response:
        return httpx.Response(206, content=DATA[:200_000], headers={
            "content-range": f"bytes 0-0/{len(DATA)}", "etag": '"v1"'})
    with pytest.raises(DownloadError, match="more than the requested range"):
        RangeReader(URL, [HOST], max_bytes=len(DATA), client=httpx.Client(transport=httpx.MockTransport(too_much)))


def _rgb(count: int = 3, dtype: str = "uint8") -> bytes:
    rng = np.random.default_rng(3)
    arr = rng.integers(1, 255, size=(count, 512, 512)).astype(dtype)
    with rasterio.MemoryFile() as mf:
        with mf.open(driver="GTiff", width=512, height=512, count=count, dtype=dtype, crs="EPSG:32643", nodata=0,
                     transform=from_origin(600000, 1430000, 10, 10), tiled=True, blockxsize=256, blockysize=256) as ds:
            ds.write(arr)
        return bytes(mf.read())


def _serve_visual(monkeypatch: pytest.MonkeyPatch, data: bytes) -> dict[str, str]:
    def handle(req: httpx.Request) -> httpx.Response:
        start, end = (int(x) for x in req.headers["range"].removeprefix("bytes=").split("-"))
        end = min(end, len(data) - 1)
        return httpx.Response(206, content=data[start:end + 1], headers={
            "content-range": f"bytes {start}-{end}/{len(data)}", "etag": '"tci"'})
    monkeypatch.setattr("bso_worker.rangefile.pinned_sync_client",
                        lambda timeout: httpx.Client(transport=httpx.MockTransport(handle)))
    return {"visual": f"https://{HOST}/TCI.tif"}


def _aoi_of(x0: float, y0: float, x1: float, y1: float) -> dict[str, Any]:
    from rasterio.warp import transform_bounds
    w, s, e, n = transform_bounds("EPSG:32643", "EPSG:4326", x0, y0, x1, y1)
    return {"type": "Polygon", "coordinates": [[[w, s], [e, s], [e, n], [w, n], [w, s]]]}


def test_source_preview_copies_the_providers_rgb_window_unchanged(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    from bso_worker.ops import source_preview

    data = _rgb()
    spec = {"inputs": [{"version_id": "v", "processing_baseline": None, "assets": _serve_visual(monkeypatch, data)}],
            "allowed_hosts": [HOST], "max_download_bytes": 1 << 22, "aoi": _aoi_of(601000, 1427000, 602000, 1428000)}
    res = source_preview(spec, tmp_path)
    assert res["kind"] == "source_preview" and res["input_details"][0]["etag"] == '"tci"'
    with rasterio.open(tmp_path / res["path"]) as out, rasterio.MemoryFile(data) as mf, mf.open() as src:
        from rasterio.windows import from_bounds
        win = from_bounds(*out.bounds, transform=src.transform).round_offsets().round_lengths()
        assert out.count == 3 and out.dtypes[0] == "uint8" and out.nodata == 0
        assert np.array_equal(out.read(), src.read(window=win))  # no stretch, no recolouring


def test_source_preview_needs_an_area_and_an_8_bit_rgb_asset(monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> None:
    from bso_worker.errors import OperationError
    from bso_worker.ops import source_preview

    aoi = _aoi_of(601000, 1427000, 602000, 1428000)
    base = {"allowed_hosts": [HOST], "max_download_bytes": 1 << 22}
    with pytest.raises(OperationError) as err:
        source_preview({**base, "aoi": None, "inputs": [{"version_id": "v", "assets": {"visual": "https://x/y"}}]}, tmp_path)
    assert err.value.code == "AOI_REQUIRED"
    assets = _serve_visual(monkeypatch, _rgb(count=1, dtype="uint16"))
    with pytest.raises(OperationError) as err:
        source_preview({**base, "aoi": aoi, "inputs": [{"version_id": "v", "assets": assets}]}, tmp_path)
    assert err.value.code == "INPUT_NOT_RGB"
    with pytest.raises(OperationError) as err:  # CDSE TCI is s3:// JPEG2000: not fetchable here
        source_preview({**base, "aoi": aoi, "inputs": [{"version_id": "v", "assets": {"TCI_10m": "s3://eodata/x.jp2"}}]}, tmp_path)
    assert err.value.code == "INPUT_NOT_FETCHABLE"


def _dropping(first_ok: int, drops: int) -> httpx.Client:
    """Serves `first_ok` requests, then drops the next `drops` connections, then serves again."""
    client, seen = _server()
    inner = client._transport.handler  # type: ignore[attr-defined]
    count = {"n": 0}

    def handle(req: httpx.Request) -> httpx.Response:
        count["n"] += 1
        if first_ok < count["n"] <= first_ok + drops:
            raise httpx.RemoteProtocolError("Server disconnected without sending a response.", request=req)
        return inner(req)

    client._transport.handler = handle  # type: ignore[attr-defined]
    return client


def test_a_dropped_kept_alive_connection_is_retried_once_then_reported_as_retryable() -> None:
    """S3 closing an idle connection surfaced as INPUT_NOT_GEOTIFF (M05-S1): it is a transport
    failure, retried once, and recorded as the reader's failure if it persists."""
    with (_reader(URL, [HOST], max_bytes=len(DATA), client=_dropping(1, 1)) as r,
          rasterio.open(URL, driver="GTiff", opener=opener_for(r, URL)) as ds):
        assert ds.width > 0  # the first header read was dropped once and retried
    # Persistent drops: whatever rasterio raises across its C layer, the operation reports the
    # reader's recorded failure, retryable, never "not a GeoTIFF".
    from bso_worker import ops
    from bso_worker.errors import OperationError
    from bso_worker.rangefile import RangeReader as Real

    def reader(url: str, hosts: list[str], *, max_bytes: int, expected_etag: str | None = None) -> Real:
        return Real(url, hosts, max_bytes=max_bytes, expected_etag=expected_etag, client=_dropping(1, 100))

    import bso_worker.rangefile as rf
    real, rf.RangeReader = rf.RangeReader, reader  # type: ignore[assignment,misc]
    try:
        with pytest.raises(OperationError) as err:
            ops._read_guarded({"allowed_hosts": [HOST], "max_download_bytes": len(DATA)}, [URL],
                              lambda op: rasterio.open(URL, driver="GTiff", opener=op[0]))
    finally:
        rf.RangeReader = real  # type: ignore[misc]
    assert err.value.code == "INPUT_DOWNLOAD_RETRYABLE" and err.value.retryable


def test_a_replay_pinned_to_a_recorded_etag_reports_the_original_as_unavailable(monkeypatch) -> None:
    """T34: the source now serves another version, so the original bytes are gone; the replay
    says so instead of silently reading the new object."""
    import bso_worker.rangefile as rf
    from bso_worker import ops
    from bso_worker.errors import OperationError

    real = rf.RangeReader
    monkeypatch.setattr(rf, "RangeReader", lambda url, hosts, *, max_bytes, expected_etag=None:
                        real(url, hosts, max_bytes=max_bytes, expected_etag=expected_etag, client=_server()[0]))
    spec = {"allowed_hosts": [HOST], "max_download_bytes": len(DATA), "pinned_etags": {URL: '"v0"'}}
    with pytest.raises(OperationError) as err:
        ops._read_guarded(spec, [URL], lambda op: None)
    assert err.value.code == "ORIGINAL_INPUT_UNAVAILABLE" and '"v0"' in str(err.value)
    spec["pinned_etags"] = {URL: '"v1"'}   # the recorded version is still served: reads proceed
    assert ops._read_guarded(spec, [URL], lambda op: "read")[0] == "read"
