"""Bounded image intake (ADR A11 P0): JPEG/PNG only, content-verified, decoded in a resource-limited
child process, re-encoded (drops EXIF/GPS/ICC/embedded data), orientation applied, longest edge <= 4096.
Extension and the client's Content-Type are never trusted. No SVG, archives, video or audio.
"""

from __future__ import annotations

import json
import resource
import subprocess
import sys
from dataclasses import dataclass

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 20_000_000
MAX_EDGE = 4096
MAX_OUTPUT_BYTES = 8 * 1024 * 1024
MAX_ASSETS_PER_DRAFT = 6
TIMEOUT_S = 20

# Runs in the child: decode, validate, re-encode. Prints one JSON line, then the image bytes.
_CHILD = r"""
import io, json, sys
from PIL import Image, ImageOps
Image.MAX_IMAGE_PIXELS = @PX@
data = sys.stdin.buffer.read()
try:
    head = data[:8]
    kind = "JPEG" if head[:3] == b"\xff\xd8\xff" else "PNG" if head == b"\x89PNG\r\n\x1a\n" else None
    if kind is None:
        raise ValueError("not a JPEG or PNG file")
    im = Image.open(io.BytesIO(data))
    if im.format != kind or im.width * im.height > @PX@:
        raise ValueError("unsupported or oversized image")
    im.load()
    im = ImageOps.exif_transpose(im)
    im.thumbnail((@EDGE@, @EDGE@))
    out = io.BytesIO()
    if kind == "JPEG":
        im.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    else:
        im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB").save(out, "PNG", optimize=True)
    sys.stdout.buffer.write((json.dumps({"ok": True, "type": "image/jpeg" if kind == "JPEG" else "image/png", "w": im.width, "h": im.height}) + "\n").encode())
    sys.stdout.buffer.write(out.getvalue())
except Exception as e:  # decoder errors of any kind: the file is refused, details stay server-side
    sys.stdout.buffer.write((json.dumps({"ok": False}) + "\n").encode())
""".replace("@PX@", str(MAX_PIXELS)).replace("@EDGE@", str(MAX_EDGE))


class MediaRejected(ValueError):
    """The upload is refused; the message is safe to show to the person."""


@dataclass(frozen=True)
class Sanitized:
    media_type: str
    width: int
    height: int
    data: bytes


def _limits() -> None:  # pragma: no cover - runs in the child before exec
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT_S, TIMEOUT_S))
    resource.setrlimit(resource.RLIMIT_NOFILE, (16, 16))


def sanitize(data: bytes) -> Sanitized:
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise MediaRejected("The file is empty or larger than 10 MiB.")
    try:
        p = subprocess.run([sys.executable, "-I", "-c", _CHILD], input=data, capture_output=True, timeout=TIMEOUT_S + 5, preexec_fn=_limits, check=False)  # noqa: S603
    except subprocess.TimeoutExpired as exc:
        raise MediaRejected("The image took too long to process and was refused.") from exc
    head, _, body = p.stdout.partition(b"\n")
    try:
        meta = json.loads(head)
    except ValueError:
        meta = {"ok": False}
    if p.returncode != 0 or not meta.get("ok") or not body or len(body) > MAX_OUTPUT_BYTES:
        raise MediaRejected("Only genuine JPEG or PNG images up to 10 MiB and 20 megapixels are accepted.")
    return Sanitized(meta["type"], int(meta["w"]), int(meta["h"]), body)
