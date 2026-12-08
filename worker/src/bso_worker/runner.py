"""Child-process entry point for one operation run (M02-S5).

`python -m bso_worker.runner <module:function> <spec.json>` imports the operation, calls it with
the spec and its working directory, and writes result.json next to the spec. The parent sets
resource limits (address space, CPU, file size) before exec and a wall-clock timeout, and passes
no secrets in the environment: the child never sees database or storage credentials.
"""

from __future__ import annotations

import errno
import importlib
import json
import os
import sys
from pathlib import Path
from typing import Any

# Imported, never defined here: run with -m, this module is __main__, and a class defined in it
# would not be the one operations raise.
from bso_worker.errors import OperationError


def _write(workdir: Path, result: dict[str, Any]) -> None:
    (workdir / "result.json").write_text(json.dumps(result))


def _apply_limits() -> None:
    """Resource limits for this process, set before the operation is imported."""
    import resource

    limits = json.loads(os.environ.get("BSO_CHILD_LIMITS", "{}"))
    for name, key in (("as", resource.RLIMIT_AS), ("cpu", resource.RLIMIT_CPU), ("fsize", resource.RLIMIT_FSIZE)):
        if name in limits:
            resource.setrlimit(key, (int(limits[name]), int(limits[name])))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))  # no core dumps of possibly sensitive data


def main(argv: list[str]) -> int:
    _apply_limits()
    target, spec_path = argv[1], Path(argv[2])
    workdir = spec_path.parent
    module, _, function = target.partition(":")
    try:
        operation = getattr(importlib.import_module(module), function)
        output = operation(json.loads(spec_path.read_text()), workdir)
    except OSError as exc:
        if exc.errno != errno.EFBIG:  # RLIMIT_FSIZE: Python ignores SIGXFSZ, so the write fails
            _write(workdir, {"ok": False, "code": "OPERATION_ERROR",
                             "message": f"{type(exc).__name__}: {exc}"[:2000], "retryable": False})
            return 2
        _write(workdir, {"ok": False, "code": "RESOURCE_LIMIT", "message": "file size limit reached",
                         "retryable": False})
        return 3
    except MemoryError:
        _write(workdir, {"ok": False, "code": "RESOURCE_LIMIT", "message": "memory limit reached",
                         "retryable": False})
        return 3
    except OperationError as exc:
        _write(workdir, {"ok": False, "code": exc.code, "message": str(exc), "retryable": exc.retryable})
        return 2
    except Exception as exc:  # reported to the parent, which records it on the attempt
        _write(workdir, {"ok": False, "code": "OPERATION_ERROR",
                         "message": f"{type(exc).__name__}: {exc}"[:2000], "retryable": False})
        return 2
    _write(workdir, {"ok": True, **output})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
