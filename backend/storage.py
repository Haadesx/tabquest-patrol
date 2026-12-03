"""Store, Task_File and Trace file I/O. The only module that writes them.

The Storage_Dir is ``ctx.data_dir`` (the gateway hands it to the hooks), created
if missing. Layout::

    <storage>/store.json     one JSON file, schema-versioned
    <storage>/tasks/         Task_Files the app generated from goal text
    <storage>/traces/        one Trace file per Run
    <storage>/codegen/       codegen output
    <storage>/locks/         lock files (v1.3): store.lock, run-<targetId>.lock, outbox.lock
    <storage>/outbox/        notifications the MCP server queued for the gateway (v1.3)

Every write goes through a temp file in the same directory and ``os.replace``.

Two processes use the Storage_Dir (v1.3): the gateway, which runs the routes, and
the Patrol MCP server, which the agent starts. Every Store read and read-modify-write
holds the Store lock, an OS file lock, so neither process loses the other's write.
"""

from __future__ import annotations

import copy
import json
import os
import re
import secrets
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator, TypeVar

from . import patrol_core as pc

T = TypeVar("T")

STORE_FILE = "store.json"
TASKS_DIR = "tasks"
TRACES_DIR = "traces"
CODEGEN_DIR = "codegen"
LOCKS_DIR = "locks"
OUTBOX_DIR = "outbox"
OUTBOX_LOCK_FILE = "outbox.lock"
STORE_LOCK_FILE = "store.lock"
#: How long a Store read or write waits for another process before it fails.
STORE_LOCK_TIMEOUT_S = 30.0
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
    for sub in (TASKS_DIR, TRACES_DIR, CODEGEN_DIR, LOCKS_DIR, OUTBOX_DIR):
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
# Locks shared with other processes (v1.3)
# --------------------------------------------------------------------------


def _os_try_lock(fh: Any) -> bool:
    if os.name == "nt":
        import msvcrt

        fh.seek(0)
        try:
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _os_unlock(fh: Any) -> None:
    if os.name == "nt":
        import msvcrt

        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


class ProcessLock:
    """An exclusive OS lock on the first byte of one lock file.

    ``msvcrt.locking`` on Windows, ``fcntl.flock`` elsewhere. Each instance is one
    handle: two instances on the same file exclude each other, in one process or
    in two. The OS drops the lock when its process exits, so a crash leaves no
    stale lock behind (Requirement 25.3).
    """

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._fh: Any = None

    @property
    def held(self) -> bool:
        return self._fh is not None

    def acquire(self, timeout: float = 0.0) -> bool:
        """Take the lock, waiting up to ``timeout`` seconds. Returns whether it was taken."""
        if self._fh is not None:
            raise RuntimeError("this lock handle already holds the lock")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(self.path, "a+b")
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            if _os_try_lock(fh):
                self._fh = fh
                return True
            if time.monotonic() >= deadline:
                fh.close()
                return False
            time.sleep(0.02)

    def release(self) -> None:
        fh, self._fh = self._fh, None
        if fh is None:
            return
        try:
            _os_unlock(fh)
        except OSError:
            pass
        finally:
            fh.close()


def run_lock(target_id: str) -> ProcessLock:
    """The run lock of one Target: ``locks/run-<targetId>.lock`` (Requirement 25.1)."""
    safe_segment(target_id)
    return ProcessLock(resolve_inside(storage_dir(), f"{LOCKS_DIR}/run-{target_id}.lock"))


_store_lock_depth = 0
_store_process_lock: ProcessLock | None = None


@contextmanager
def _store_locked() -> Iterator[None]:
    """The thread lock, then the Store lock shared with other processes.

    Re-entrant within one thread: only the outermost call takes the file lock.
    Raises :class:`StorageError` when another process holds it for longer than
    :data:`STORE_LOCK_TIMEOUT_S`.
    """
    global _store_lock_depth, _store_process_lock
    with _lock:
        if _store_lock_depth == 0:
            lock = ProcessLock(storage_dir() / LOCKS_DIR / STORE_LOCK_FILE)
            if not lock.acquire(STORE_LOCK_TIMEOUT_S):
                raise StorageError("storage", "the store is locked by another process; try again")
            _store_process_lock = lock
        _store_lock_depth += 1
        try:
            yield
        finally:
            _store_lock_depth -= 1
            if _store_lock_depth == 0 and _store_process_lock is not None:
                _store_process_lock.release()
                _store_process_lock = None


# --------------------------------------------------------------------------
# Store
# --------------------------------------------------------------------------


def read_store() -> pc.Store:
    """Read and validate the Store. A missing file reads as an empty Store."""
    with _store_locked():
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
    with _store_locked():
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
# Outbox (v1.3): notifications queued by a process without gateway state
# --------------------------------------------------------------------------

_outbox_seq = 0
_OUTBOX_NAME_RE = re.compile(r"^[0-9]{20}-[0-9]{8}-[0-9]{6}-[0-9a-f]{8}\.json$")


def queue_notification(note: dict) -> str:
    """Write one notification (``title``, ``body``, ``meta``) to the Outbox.

    File names sort in queue order: nanosecond time, process id, a per-process
    sequence number and a random suffix. Returns the path relative to the Storage_Dir.
    """
    global _outbox_seq
    with _lock:
        _outbox_seq = (_outbox_seq + 1) % 1_000_000
        seq = _outbox_seq
    name = f"{time.time_ns():020d}-{os.getpid() % 100_000_000:08d}-{seq:06d}-{secrets.token_hex(4)}.json"
    rel = f"{OUTBOX_DIR}/{name}"
    data = json.dumps({"title": note["title"], "body": note["body"], "meta": note.get("meta", {})}).encode("utf-8")
    _atomic_write_bytes(resolve_inside(storage_dir(), rel), data)
    return rel


def outbox_entries() -> list[tuple[str, dict]]:
    """Queued notifications, oldest first. A file that does not parse is skipped and left in place."""
    d = storage_dir() / OUTBOX_DIR
    if not d.is_dir():
        return []
    out: list[tuple[str, dict]] = []
    for p in sorted(d.iterdir(), key=lambda x: x.name):
        if not _OUTBOX_NAME_RE.match(p.name):
            continue  # temp files of a write in progress, or anything else
        try:
            note = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(note, dict) and isinstance(note.get("title"), str) and isinstance(note.get("body"), str):
            meta = note.get("meta")
            out.append((f"{OUTBOX_DIR}/{p.name}", {"title": note["title"], "body": note["body"],
                                                     "meta": meta if isinstance(meta, dict) else {}}))
    return out


@contextmanager
def outbox_locked(timeout: float = 0.0) -> Iterator[bool]:
    """The Outbox drain lock: yields whether it was taken, so one drain runs at a time."""
    lock = ProcessLock(storage_dir() / LOCKS_DIR / OUTBOX_LOCK_FILE)
    got = lock.acquire(timeout)
    try:
        yield got
    finally:
        if got:
            lock.release()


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
