"""Test-only operations for the M02-S5 engine tests. Never in the production registry
(bso_worker.jobs.OPERATIONS); the API's operation allowlist also refuses these names."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

from bso_worker.errors import OperationError


def ok(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    (workdir / "output.tif").write_bytes(b"II*\x00" + spec["operation"]["name"].encode() * 64)
    delay = float(spec["parameters"].get("sleep", 0))
    time.sleep(delay)
    return {"path": "output.tif", "crs": "EPSG:4326", "shape": [4, 4]}


def flaky(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    raise OperationError("UPSTREAM_BUSY", "try again later", retryable=True)


def broken(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    raise ValueError("bad input")


def sleepy(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    if "pidfile" in spec["parameters"]:
        Path(spec["parameters"]["pidfile"]).write_text(str(os.getpid()))
    time.sleep(60)
    return {"path": "output.tif", "crs": "EPSG:4326", "shape": [1, 1]}


def hog_memory(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    blocks = [bytearray(64 * 1024 * 1024) for _ in range(64)]  # 4 GiB, over the test limit
    return {"path": str(len(blocks)), "crs": "", "shape": [0, 0]}


def write_huge(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    with (workdir / "output.tif").open("wb") as fh:
        for _ in range(64):
            fh.write(b"\0" * 1024 * 1024)  # 64 MiB, over the test file-size limit
    return {"path": "output.tif", "crs": "", "shape": [0, 0]}


def escape(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    return {"path": "../../etc/passwd", "crs": "", "shape": [0, 0]}


def environment(spec: dict[str, Any], workdir: Path) -> dict[str, Any]:
    (workdir / "output.tif").write_text("\n".join(sorted(os.environ)))
    return {"path": "output.tif", "crs": "EPSG:4326", "shape": [1, 1]}
