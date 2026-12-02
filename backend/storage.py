"""Store, Task_File and Trace file I/O. The only module that writes them.

The Storage_Dir is ``ctx.data_dir`` (the gateway hands it to the hooks), created
if missing. Layout::

    <storage>/store.json     one JSON file, schema-versioned
    <storage>/tasks/         Task_Files the app generated from goal text
    <storage>/traces/        one Trace file per Run
    <storage>/codegen/       codegen output

Every write goes through a temp file in the same directory and ``os.replace``.
"""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, TypeVar

from . import patrol_core as pc

T = TypeVar("T")

STORE_FILE = "store.json"
TASKS_DIR = "tasks"
TRACES_DIR = "traces"
CODEGEN_DIR = "codegen"
MAX_TRACE_BYTES = 10 * 1024 * 1024

_SEGMENT_RE = re.compile(r"^[a-z0-9-]+$")


class StorageError(Exception):
    """A storage failure that names the failing field or path check."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


class PathEscapeError(StorageError):
    def __init__(self, message: str = "path escapes the storage directory") -> None:
        super().__init__("path", message)


class TraceTooLargeError(StorageError):
    def __init__(self) -> None:
        super().__init__("trace", f"trace file exceeds {MAX_TRACE_BYTES} bytes")


# --------------------------------------------------------------------------
# Directory resolution and path guards
# --------------------------------------------------------------------------

_lock = threading.RLock()
_base: Path | None = None


def resolve_storage_dir(ctx: Any) -> Path:
    """``Path(ctx.data_dir)``, created if missing, as issue-radar does."""
    data_dir = getattr(ctx, "data_dir", None)
    if data_dir is None:
        raise StorageError("data_dir", "the gateway context has no data_dir")
    base = Path(data_dir)
    base.mkdir(parents=True, exist_ok=True)
    return base


def bind(base: Path | str) -> Path:
    """Use ``base`` as the Storage_Dir for the module-level functions."""
    global _base
    p = Path(base)
    p.mkdir(parents=True, exist_ok=True)
    with _lock:
        _base = p
    for sub in (TASKS_DIR, TRACES_DIR, CODEGEN_DIR):
        (p / sub).mkdir(exist_ok=True)
    return p


def unbind() -> None:
    global _base
    with _lock:
        _base = None


def storage_dir() -> Path:
    if _base is None:
        raise StorageError("storage", "the storage directory is not set up yet")
    return _base


def safe_segment(segment: str) -> str:
    """Accept only lowercase letters, digits and hyphens."""
    if not isinstance(segment, str) or not _SEGMENT_RE.match(segment):
        raise StorageError("id", "must be lowercase letters, digits and hyphens")
    return segment


def resolve_inside(base: Path | str, candidate: Path | str) -> Path:
    """Resolve ``candidate`` against ``base`` and reject any escape."""
    root = Path(base).resolve()
    target = (root / candidate).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        raise PathEscapeError() from None
    return target


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# --------------------------------------------------------------------------
# Store
# --------------------------------------------------------------------------


def read_store() -> pc.Store:
    """Read and validate the Store. A missing file reads as an empty Store."""
    with _lock:
        return _read_store_locked()


def _read_store_locked() -> pc.Store:
    path = storage_dir() / STORE_FILE
    if not path.exists():
        return pc.empty_store()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise StorageError("store", f"store file is not readable JSON ({type(exc).__name__})") from None
    result = pc.validate_store(raw)
    if not result.ok:
        raise StorageError(result.field, result.message)
    return result.value


def mutate_store(fn: Callable[[pc.Store], T]) -> T:
    """Apply ``fn`` to a copy of the Store and write the result atomically.

    ``fn`` may change its argument in place and may return a value, which is
    passed back. If ``fn`` raises, or the result fails validation, nothing is
    written. Retention keeps 20 Runs per Target and deletes dropped Trace files
    after the write succeeds.
    """
    with _lock:
        current = _read_store_locked()
        working = copy.deepcopy(current)
        result = fn(working)
        dropped_paths: list[str] = []
        for tid in list(working.get("runs", {})):
            runs = working["runs"][tid]
            if not isinstance(runs, list):
                continue
            kept, dropped = pc.apply_retention(runs, pc.MAX_RUNS_PER_TARGET)
            working["runs"][tid] = kept
            dropped_paths.extend(r["tracePath"] for r in dropped if r.get("tracePath"))
        check = pc.validate_store(working)
        if not check.ok:
            raise StorageError(check.field, check.message)
        data = json.dumps(working, indent=2, sort_keys=True).encode("utf-8")
        _atomic_write_bytes(storage_dir() / STORE_FILE, data)
        for rel in dropped_paths:
            delete_file(rel)
        return result


# --------------------------------------------------------------------------
# Task files, traces, codegen output
# --------------------------------------------------------------------------


def write_task_file(task_id: str, task: dict) -> str:
    """Write a generated Task_File. Returns its path relative to the Storage_Dir."""
    safe_segment(task_id)
    rel = f"{TASKS_DIR}/{task_id}.json"
    path = resolve_inside(storage_dir(), rel)
    _atomic_write_bytes(path, json.dumps(task, indent=2).encode("utf-8"))
    return rel


def trace_rel_path(run_id: str) -> str:
    safe_segment(run_id)
    return f"{TRACES_DIR}/{run_id}.json"


def trace_abs_path(run_id: str) -> Path:
    return resolve_inside(storage_dir(), trace_rel_path(run_id))


def codegen_dir(target_id: str) -> Path:
    safe_segment(target_id)
    d = resolve_inside(storage_dir(), f"{CODEGEN_DIR}/{target_id}")
    d.mkdir(parents=True, exist_ok=True)
    return d


def resolve_stored(rel: str) -> Path:
    """Resolve a stored relative path, refusing escapes."""
    return resolve_inside(storage_dir(), rel)


def read_trace_json(rel: str, max_bytes: int = MAX_TRACE_BYTES) -> Any:
    """Read a stored Trace file under a size limit, never reading more than the limit."""
    path = resolve_stored(rel)
    if not path.is_file():
        raise StorageError("trace", "trace file is missing")
    size = path.stat().st_size
    if size > max_bytes:
        raise TraceTooLargeError()
    with path.open("rb") as fh:
        data = fh.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise TraceTooLargeError()
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise StorageError("trace", "trace file is not valid JSON") from None


def delete_file(rel: str) -> None:
    """Delete a stored file if present. Ignores a missing file; refuses escapes."""
    try:
        path = resolve_stored(rel)
    except PathEscapeError:
        return
    try:
        path.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        pass


def delete_dir(rel: str) -> None:
    import shutil

    try:
        path = resolve_stored(rel)
    except PathEscapeError:
        return
    shutil.rmtree(path, ignore_errors=True)
