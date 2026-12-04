"""Route handlers for ``targets``, ``run``, ``report``, ``codegen``, ``draft-fix`` and ``state``.

The handlers are plain functions that take parsed input and return a
:class:`Response`. A thin adapter (:func:`build_routes`) turns them into gateway
route records and runs them in a worker thread, so a long CLI run never blocks
the gateway's event loop. ``aiohttp`` is imported only when a response is built.

Trace text (explanations, containers) travels as JSON string values and is
never interpreted. Only the TabQuest CLI explores pages.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs

from . import cli_runner, patrol_core as pc, setup_hint, storage

APP_NAME = "tabquest-patrol"
ENV_HOME = "TABQUEST_HOME"
EXPLORE_TIMEOUT_S = 180.0
CODEGEN_TIMEOUT_S = 60.0
MAX_TASK_FILE_BYTES = 1024 * 1024
MAX_SPEC_BYTES = 1024 * 1024
MAX_SPEC_SOURCE_BYTES = 64 * 1024  # Requirement 43.2: largest spec whose text draft-fix returns
MESSAGE_TAIL_CHARS = 300
MAX_FINDING_KEY_CHARS = 4096

logger = logging.getLogger("kirocrew.app.tabquest-patrol")


# --------------------------------------------------------------------------
# Responses
# --------------------------------------------------------------------------


@dataclass
class Response:
    status: int
    body: dict


def ok(body: dict, status: int = 200) -> Response:
    return Response(status, body)


def error(status: int, code: str, message: str, field: str | None = None) -> Response:
    err: dict[str, Any] = {"code": code, "message": message}
    if field:
        err["field"] = field
    return Response(status, {"error": err})


def validation_error(field: str, message: str) -> Response:
    return error(400, "validation", f"{field}: {message}", field)


def not_found(what: str) -> Response:
    return error(404, "not-found", f"{what} was not found")


def busy(target_id: str) -> Response:
    return error(409, "busy", f"a run for target {target_id} is already in progress")


def storage_failure(exc: storage.StorageError) -> Response:
    return error(500, "storage", f"{exc.field}: {exc.message}", exc.field)


_ABS_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|/)[^\s\"'<>|:*?]+(?:[\\/][^\s\"'<>|:*?]+)+")


def scrub_text(text: str) -> str:
    """Replace absolute file system paths in free text with ``<path>``."""
    return _ABS_PATH.sub("<path>", text)


#: ANSI escapes: CSI (``ESC [`` ... final byte), OSC (``ESC ]`` ... BEL or ``ESC \\``), or
#: any other ``ESC`` with the character after it (Requirement 29.1).
_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[\s\S]?)")
_CONTROLS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def clean_cli_text(text: str) -> str:
    """CLI output without terminal escapes or control characters, keeping line feeds and tabs.

    Playwright's call log colours its lines (``ESC[2m`` ... ``ESC[22m``); in a Patrol
    error message those bytes are noise (v1.4, issue #13).
    """
    return _CONTROLS.sub("", _ANSI.sub("", text))


def guard(value: Any, keep: tuple[str, ...] = ()) -> Any:
    """Strip the storage directory from every string in a response.

    ``keep`` lists strings that must be left as they are (the TABQUEST_HOME the
    user supplied).
    """
    try:
        base = str(storage.storage_dir())
    except storage.StorageError:
        return value
    variants = {base, base.replace("\\", "/"), str(Path(base).resolve()), str(Path(base).resolve()).replace("\\", "/")}
    variants = {v for v in variants if v}

    def walk(v: Any) -> Any:
        if isinstance(v, str):
            if v in keep:
                return v
            out = v
            for variant in sorted(variants, key=len, reverse=True):
                out = out.replace(variant, "<storage>")
            return out
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v

    return walk(value)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


# --------------------------------------------------------------------------
# TABQUEST_HOME and shared state
# --------------------------------------------------------------------------


def resolve_home(store: pc.Store) -> tuple[str | None, str]:
    """TABQUEST_HOME from Patrol_State first, then the environment. Source is
    ``state``, ``environment`` or ``unset``."""
    home = store.get("state", {}).get("tabquestHome")
    if isinstance(home, str) and home.strip():
        return home, "state"
    env = os.environ.get(ENV_HOME)
    if env and env.strip():
        return env, "environment"
    return None, "unset"


def _cli_problem(exc: cli_runner.CliError) -> Response:
    return error(400, exc.code, exc.message)


_busy: set[str] = set()
_busy_lock = threading.Lock()
#: The run lock each claimed Target holds, shared with other processes (v1.3).
_run_locks: dict[str, storage.ProcessLock] = {}


def _claim(target_id: str) -> bool:
    """Claim a Target for one run or removal, in this process and across processes.

    The in-memory set covers this process; the Target's run lock file covers the
    other process (the gateway or the Patrol MCP server), Requirement 25.1.
    """
    with _busy_lock:
        if target_id in _busy:
            return False
        try:
            lock: storage.ProcessLock | None = storage.run_lock(target_id)
        except storage.StorageError:
            lock = None  # no Storage_Dir or an id that is not a path segment: this process only
        if lock is not None:
            if not lock.acquire(0):
                return False
            _run_locks[target_id] = lock
        _busy.add(target_id)
        return True


def _release(target_id: str) -> None:
    with _busy_lock:
        _busy.discard(target_id)
        lock = _run_locks.pop(target_id, None)
    if lock is not None:
        lock.release()


def reset_busy() -> None:
    with _busy_lock:
        _busy.clear()
        locks = list(_run_locks.values())
        _run_locks.clear()
    for lock in locks:
        lock.release()


def _latest_run(store: pc.Store, target_id: str) -> dict | None:
    runs = store["runs"].get(target_id) or []
    return runs[-1] if runs else None


def _find_target(store: pc.Store, target_id: Any) -> dict | None:
    if not isinstance(target_id, str):
        return None
    for t in store["targets"]:
        if t["targetId"] == target_id:
            return t
    return None


def _task_view(target: dict) -> dict:
    ref = target["taskRef"]
    return {"kind": ref["kind"], "name": Path(ref["taskPath"]).name}


def _task_label(target: dict) -> str:
    ref = target["taskRef"]
    return pc.task_label(ref["kind"], Path(ref["taskPath"]).name, target.get("goalText"))


# --------------------------------------------------------------------------
# state
# --------------------------------------------------------------------------


def state_read() -> Response:
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    home, source = resolve_home(store)
    cli_found = True
    problem: dict | None = None
    try:
        cli_runner.resolve_cli(home)
    except cli_runner.CliError as exc:
        cli_found = False
        problem = {"code": exc.code, "message": exc.message}
    latest = [r[-1]["startedAt"] for r in store["runs"].values() if r]
    body: dict[str, Any] = {
        "targetCount": len(store["targets"]),
        "tabquestHomeSource": source,
        "cliFound": cli_found,
        "latestRunAt": max(latest) if latest else None,
    }
    if source == "state":
        body["tabquestHome"] = home
    keep: tuple[str, ...] = (home,) if source == "state" and home else ()
    if problem:
        body["cliProblem"] = problem
        # Requirement 40: the one-command setup line, shown only while the CLI is missing.
        body["setupCommand"] = setup_hint.setup_command()
        keep += (body["setupCommand"],)
    return ok(guard(body, keep=keep))


def state_write(body: Any) -> Response:
    if not isinstance(body, dict) or "tabquestHome" not in body:
        return validation_error("tabquestHome", "is required")
    value = body["tabquestHome"]
    if value is None:
        new_home: str | None = None
    else:
        if not isinstance(value, str) or not value.strip():
            return validation_error("tabquestHome", "must be a non-empty string")
        if "\x00" in value:
            return validation_error("tabquestHome", "contains an invalid character")
        try:
            is_dir = Path(value).is_dir()
        except (OSError, ValueError):
            is_dir = False
        if not is_dir:
            return validation_error("tabquestHome", "must be an existing directory")
        new_home = value.strip()

    def apply(store: pc.Store) -> None:
        store["state"]["tabquestHome"] = new_home

    try:
        storage.mutate_store(apply)
    except storage.StorageError as exc:
        return storage_failure(exc)
    return state_read()


# --------------------------------------------------------------------------
# targets
# --------------------------------------------------------------------------


def targets_list() -> Response:
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    items = []
    for t in store["targets"]:
        latest = _latest_run(store, t["targetId"])
        items.append(
            {
                "targetId": t["targetId"],
                "url": t["url"],
                "task": _task_view(t),
                "taskLabel": _task_label(t),
                "status": latest["verdict"]["status"] if latest else "not-run",
                "latestRunAt": latest["startedAt"] if latest else None,
            }
        )
    return ok(guard({"targets": items}))


def _load_provided_task(task_path: Any) -> tuple[str | None, Response | None]:
    if not isinstance(task_path, str) or not task_path.strip() or "\x00" in task_path:
        return None, validation_error("taskPath", "must be a non-empty string")
    path = Path(task_path)
    try:
        if not path.is_file():
            return None, validation_error("taskPath", "must be an existing regular file")
        if path.stat().st_size > MAX_TASK_FILE_BYTES:
            return None, validation_error("taskPath", "file is too large")
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, validation_error("taskPath", "must be a readable JSON file")
    check = pc.validate_task_file(raw)
    if not check.ok:
        return None, validation_error(f"taskPath.{check.field}", check.message)
    return str(path.resolve()), None


def targets_add(body: Any) -> Response:
    if not isinstance(body, dict):
        return validation_error("body", "must be a JSON object")
    url = body.get("url")
    if not pc.is_http_url(url):
        return validation_error("url", "must be an http or https URL")
    has_path = body.get("taskPath") is not None
    has_goal = body.get("goalText") is not None
    if has_path == has_goal:
        return validation_error("taskPath", "supply exactly one of taskPath or goalText")

    target_id = pc.generate_target_id(secrets.token_hex(6))
    written_rel: str | None = None
    if has_goal:
        gen = pc.generate_task_file(target_id, url, body["goalText"])
        if not gen.ok:
            return validation_error(gen.field, gen.message)
        try:
            written_rel = storage.write_task_file(target_id, gen.value)
        except storage.StorageError as exc:
            return storage_failure(exc)
        task_ref = {"kind": "generated", "taskPath": written_rel}
    else:
        resolved, bad = _load_provided_task(body["taskPath"])
        if bad is not None:
            return bad
        task_ref = {"kind": "provided", "taskPath": resolved}

    target = {"targetId": target_id, "url": url, "taskRef": task_ref, "createdAt": now_iso()}
    if has_goal:
        target["goalText"] = body["goalText"]

    def apply(store: pc.Store) -> None:
        store["targets"].append(target)
        store["runs"].setdefault(target_id, [])

    try:
        storage.mutate_store(apply)
    except storage.StorageError as exc:
        if written_rel:
            storage.delete_file(written_rel)
        return storage_failure(exc)
    return ok({"targetId": target_id}, 201)


def targets_remove(target_id: Any) -> Response:
    if not isinstance(target_id, str) or not target_id:
        return validation_error("targetId", "is required")
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    if _find_target(store, target_id) is None:
        return not_found(f"target {target_id}")
    if not _claim(target_id):
        return busy(target_id)
    removed: dict[str, Any] = {}
    try:

        def apply(s: pc.Store) -> None:
            target = _find_target(s, target_id)
            if target is None:
                raise storage.StorageError("targetId", "target was removed meanwhile")
            s["targets"].remove(target)
            removed["target"] = target
            removed["runs"] = s["runs"].pop(target_id, [])

        try:
            storage.mutate_store(apply)
        except storage.StorageError as exc:
            if exc.field == "targetId":
                return not_found(f"target {target_id}")
            return storage_failure(exc)
    finally:
        _release(target_id)
    for run in removed.get("runs", []):
        if run.get("tracePath"):
            storage.delete_file(run["tracePath"])
    ref = removed["target"]["taskRef"]
    if ref["kind"] == "generated":
        storage.delete_file(ref["taskPath"])
    storage.delete_dir(f"{storage.CODEGEN_DIR}/{target_id}")
    return ok({"removed": target_id})


# --------------------------------------------------------------------------
# run
# --------------------------------------------------------------------------


def _task_path_for(target: dict) -> Path:
    ref = target["taskRef"]
    if ref["kind"] == "generated":
        return storage.resolve_stored(ref["taskPath"])
    return Path(ref["taskPath"])


def _error_run(run_id: str, target_id: str, started: str, reason: str, message: str,
               exit_code: int | None, trace_rel: str | None, truncated: int) -> dict:
    return {
        "runId": run_id,
        "targetId": target_id,
        "startedAt": started,
        "exitCode": exit_code,
        "verdict": pc.error_verdict(reason, message, exit_code),
        "tracePath": trace_rel,
        "truncatedOutputBytes": truncated,
    }


def _execute_target(target: dict, cli: cli_runner.CliPaths) -> dict:
    """Run the CLI for one Target and build its Run record. Never raises on CLI failure."""
    target_id = target["targetId"]
    run_id = "r-" + secrets.token_hex(6)
    started = now_iso()
    trace_rel = storage.trace_rel_path(run_id)
    trace_abs = storage.trace_abs_path(run_id)
    try:
        result = cli_runner.run_explore(
            _task_path_for(target), target["url"], trace_abs, EXPLORE_TIMEOUT_S, cli=cli
        )
    except OSError as exc:
        return _error_run(run_id, target_id, started, "exit-code",
                          f"could not start the TabQuest CLI ({type(exc).__name__})", None, None, 0)
    tail = scrub_text(clean_cli_text(result.output)[-MESSAGE_TAIL_CHARS:]).strip()
    has_file = trace_abs.is_file()
    rel = trace_rel if has_file else None

    if result.timed_out:
        return _error_run(run_id, target_id, started, "timeout",
                          f"the TabQuest CLI did not finish within {int(EXPLORE_TIMEOUT_S)} seconds and was terminated",
                          None, rel, result.truncated_bytes)
    if not pc.cli_exit_carries_trace(result.exit_code):
        msg = f"the TabQuest CLI exited with code {result.exit_code}"
        if tail:
            msg += f": {tail}"
        return _error_run(run_id, target_id, started, "exit-code", msg, result.exit_code, rel, result.truncated_bytes)
    if not has_file:
        return _error_run(run_id, target_id, started, "trace-missing",
                          "the TabQuest CLI finished but wrote no trace file",
                          result.exit_code, None, result.truncated_bytes)
    try:
        raw = storage.read_trace_json(trace_rel)
    except storage.TraceTooLargeError as exc:
        storage.delete_file(trace_rel)
        return _error_run(run_id, target_id, started, "trace-too-large", exc.message,
                          result.exit_code, None, result.truncated_bytes)
    except storage.StorageError as exc:
        return _error_run(run_id, target_id, started, "trace-invalid", f"{exc.field}: {exc.message}",
                          result.exit_code, rel, result.truncated_bytes)
    summary = pc.summarise(raw)
    if not summary.ok:
        return _error_run(run_id, target_id, started, "trace-invalid", f"{summary.field}: {summary.message}",
                          result.exit_code, rel, result.truncated_bytes)
    return {
        "runId": run_id,
        "targetId": target_id,
        "startedAt": started,
        "exitCode": result.exit_code,
        "verdict": summary.value,
        "tracePath": rel,
        "truncatedOutputBytes": result.truncated_bytes,
    }


def _record_run(run: dict) -> tuple[bool, dict | None]:
    """Append a Run if its Target still exists.

    Returns whether it was stored and the Previous_Usable_Run read under the same
    store lock, so the notification decision diffs against what the Run followed.
    """
    stored: dict[str, Any] = {"v": False, "previous": None}

    def apply(store: pc.Store) -> None:
        if _find_target(store, run["targetId"]) is not None:
            runs = store["runs"].setdefault(run["targetId"], [])
            stored["previous"] = pc.deep_copy(pc.previous_usable(runs))
            runs.append(run)
            stored["v"] = True

    storage.mutate_store(apply)
    if not stored["v"] and run.get("tracePath"):
        storage.delete_file(run["tracePath"])
    return stored["v"], stored["previous"]


# --------------------------------------------------------------------------
# Notifications (v1.1)
# --------------------------------------------------------------------------

#: ``notifier(title, body, meta) -> delivered``. Built by :func:`gateway_notifier`.
Notifier = Callable[[str, str, dict], bool]


def gateway_notifier(request: Any, ctx: Any) -> Notifier | None:
    """A notifier over the gateway's ``state.notify``, or ``None`` when there is none.

    The mechanism is the one ``issue-radar`` uses in ``backend/watch.py``:
    ``state.notify(source, title, body, meta=...)`` on the dashboard state that a
    route handler reaches as ``request.app["state"]``. ``ctx.http_app`` is the
    fallback, as in issue-radar's ``on_startup``.
    """
    state = None
    for holder in (getattr(request, "app", None), getattr(ctx, "http_app", None)):
        if holder is None:
            continue
        try:
            state = holder.get("state")
        except Exception:  # noqa: BLE001 - an unexpected holder is "no state"
            state = None
        if state is not None:
            break
    notify = getattr(state, "notify", None) if state is not None else None
    if not callable(notify):
        return None

    def send(title: str, body: str, meta: dict) -> bool:
        try:
            notify(APP_NAME, title, body, meta=meta)
            return True
        except Exception as exc:  # noqa: BLE001 - never fatal to a run
            logger.warning("tabquest-patrol: notification failed: %s", type(exc).__name__)
            return False

    return send


def outbox_notifier() -> Notifier:
    """A notifier for a process with no gateway state (the Patrol MCP server).

    It queues each message in the Outbox and reports it as not delivered (False),
    so ``delivered`` stays honest. The Relay in the gateway delivers it later.
    """

    def queue(title: str, body: str, meta: dict) -> bool:
        storage.queue_notification({"title": title, "body": body, "meta": meta})
        return False

    return queue


def drain_outbox(notifier: Notifier | None) -> int:
    """Deliver queued notifications oldest first; returns how many were delivered.

    Stops at the first message that is not delivered and keeps it and every later
    one, so the order holds and nothing is lost (Requirements 24.2, 24.3). Only one
    drain runs at a time, across processes.
    """
    if notifier is None:
        return 0
    delivered = 0
    with storage.outbox_locked() as got:
        if not got:
            return 0
        for rel, note in storage.outbox_entries():
            if not notifier(note["title"], note["body"], note["meta"]):
                break
            storage.delete_file(rel)
            delivered += 1
    return delivered


def _notify_run(target: dict, run: dict, previous: dict | None, notifier: Notifier | None) -> dict:
    plan = pc.plan_notifications(previous, run)
    notes = pc.notification_messages(target["url"], run, plan)
    delivered = 0
    if notifier is not None:
        for note in notes:
            if notifier(note["title"], note["body"], note["meta"]):
                delivered += 1
    return {"type": plan["type"], "alerts": len(plan["alerts"]), "delivered": delivered}


def _run_summary(run: dict) -> dict:
    v = run["verdict"]
    out: dict[str, Any] = {
        "targetId": run["targetId"],
        "runId": run["runId"],
        "status": v["status"],
        "exitCode": run["exitCode"],
        "startedAt": run["startedAt"],
    }
    if "reason" in v:
        out["reason"] = v["reason"]
    if v["status"] == "error":
        out["message"] = v.get("message", "")
    out["findingCount"] = len(v.get("findings", []))
    return out


def run_targets(body: Any, notifier: Notifier | None = None) -> Response:
    if body is None:
        body = {}
    if not isinstance(body, dict):
        return validation_error("body", "must be a JSON object")
    wanted = body.get("targetId")
    if wanted is not None and not isinstance(wanted, str):
        return validation_error("targetId", "must be a string")
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)

    if wanted is not None:
        target = _find_target(store, wanted)
        if target is None:
            return not_found(f"target {wanted}")
        targets = [target]
    else:
        targets = list(store["targets"])
        if not targets:
            return ok({"results": [], "message": "no targets exist; add one first"})

    home, _source = resolve_home(store)
    try:
        cli = cli_runner.resolve_cli(home)
    except cli_runner.CliError as exc:
        return _cli_problem(exc)

    results: list[dict] = []
    for target in targets:
        tid = target["targetId"]
        if not _claim(tid):
            if wanted is not None:
                return busy(tid)
            results.append({"targetId": tid, "status": "busy"})
            continue
        try:
            run = _execute_target(target, cli)
            try:
                stored, previous = _record_run(run)
            except storage.StorageError as exc:
                return storage_failure(exc)
            summary = _run_summary(run)
            if not stored:
                summary["note"] = "target was removed during the run; result discarded"
            else:
                summary["notification"] = _notify_run(target, run, previous, notifier)
            results.append(summary)
        finally:
            _release(tid)
    return ok(guard({"results": results}))


# --------------------------------------------------------------------------
# report
# --------------------------------------------------------------------------


def _diff_counts(diff: dict) -> dict:
    counts = {"new": 0, "fixed": 0, "unchanged": 0, "unseen": 0}
    for e in diff["entries"]:
        counts[e["status"]] += 1
    return counts


def _report_for(store: pc.Store, target: dict) -> dict:
    tid = target["targetId"]
    runs = store["runs"].get(tid) or []
    if not runs:
        return {
            "targetId": tid,
            "url": target["url"],
            "taskLabel": _task_label(target),
            "verdict": pc.not_run_verdict(),
            "latestRunAt": None,
            "runId": None,
            "diff": None,
            "counts": {"new": 0, "fixed": 0, "unchanged": 0, "unseen": 0},
            "history": [],
        }
    latest = runs[-1]
    usable = [r for r in runs if r["verdict"]["status"] not in ("error", "not-run")]
    diff = None
    counts = {"new": 0, "fixed": 0, "unchanged": 0, "unseen": 0}
    basis = None
    if usable:
        later = usable[-1]
        earlier = usable[-2] if len(usable) >= 2 else None
        diff = pc.report_diff(earlier, later)
        diff["targetId"] = tid
        counts = _diff_counts(diff)
        basis = {
            "later": later["runId"],
            "earlier": earlier["runId"] if earlier else None,
            "laterStatus": later["verdict"]["status"],
            "laterReason": later["verdict"].get("reason"),
        }
    return {
        "targetId": tid,
        "url": target["url"],
        "taskLabel": _task_label(target),
        "verdict": latest["verdict"],
        "latestRunAt": latest["startedAt"],
        "runId": latest["runId"],
        "diff": diff,
        "diffBasis": basis,
        "history": pc.run_history(runs),  # Requirement 44
        "counts": counts,
    }


def report(target_id: Any = None) -> Response:
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    if target_id is not None:
        target = _find_target(store, target_id)
        if target is None:
            return not_found(f"target {target_id}")
        return ok(guard({"reports": [_report_for(store, target)]}))
    return ok(guard({"reports": [_report_for(store, t) for t in store["targets"]]}))


# --------------------------------------------------------------------------
# codegen
# --------------------------------------------------------------------------


def _generate_spec(store: pc.Store, target_id: str, trace_rel: str) -> tuple[Path | None, Response | None]:
    """Run ``codegen`` on one stored Trace. Returns the newest spec or an error Response."""
    home, _source = resolve_home(store)
    try:
        cli = cli_runner.resolve_cli(home)
    except cli_runner.CliError as exc:
        return None, _cli_problem(exc)
    out_dir = storage.codegen_dir(target_id)
    for old in out_dir.glob("*.spec.ts"):
        old.unlink()
    result = cli_runner.run_codegen(storage.resolve_stored(trace_rel), out_dir, CODEGEN_TIMEOUT_S, cli=cli)
    if result.timed_out:
        return None, error(504, "timeout", "the TabQuest CLI codegen timed out and was terminated")
    if result.exit_code != 0:
        return None, error(502, "codegen-failed", f"codegen exited with code {result.exit_code}")
    try:
        specs = sorted(out_dir.glob("*.spec.ts"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not specs:
            return None, error(502, "codegen-failed", "codegen produced no spec file")
        spec = specs[0]
        too_large = spec.stat().st_size > MAX_SPEC_BYTES
    except OSError:
        # Requirement 43.5: a spec that vanishes while it is listed is a codegen problem, not a crash.
        return None, error(502, "codegen-failed", "the generated spec could not be read")
    if too_large:
        return None, error(502, "codegen-failed", "the generated spec is too large")
    return spec, None


def codegen(body: Any) -> Response:
    if not isinstance(body, dict):
        return validation_error("body", "must be a JSON object")
    target_id = body.get("targetId")
    if not isinstance(target_id, str) or not target_id:
        return validation_error("targetId", "is required")
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    target = _find_target(store, target_id)
    if target is None:
        return not_found(f"target {target_id}")
    trace_rel: str | None = None
    for run in reversed(store["runs"].get(target_id) or []):
        rel = run.get("tracePath")
        if rel and storage.resolve_stored(rel).is_file():
            trace_rel = rel
            break
    if trace_rel is None:
        return error(409, "no-trace", f"no trace exists for target {target_id}; run it first")
    spec, problem = _generate_spec(store, target_id, trace_rel)
    if problem is not None or spec is None:
        return problem or error(502, "codegen-failed", "codegen produced no spec file")
    text = spec.read_text(encoding="utf-8", errors="replace")
    return ok(guard({"targetId": target_id, "fileName": spec.name, "text": text}))


# --------------------------------------------------------------------------
# draft-fix (v1.1)
# --------------------------------------------------------------------------


def draft_fix(body: Any) -> Response:
    """A Markdown fix suggestion for one trap or blocked Finding of the latest usable Run."""
    if not isinstance(body, dict):
        return validation_error("body", "must be a JSON object")
    target_id = body.get("targetId")
    if not isinstance(target_id, str) or not target_id:
        return validation_error("targetId", "is required")
    key = body.get("findingKey")
    if not isinstance(key, str) or not key:
        return validation_error("findingKey", "is required")
    if len(key) > MAX_FINDING_KEY_CHARS:
        return validation_error("findingKey", "is too long")
    try:
        store = storage.read_store()
    except storage.StorageError as exc:
        return storage_failure(exc)
    target = _find_target(store, target_id)
    if target is None:
        return not_found(f"target {target_id}")
    run = pc.previous_usable(store["runs"].get(target_id) or [])
    if run is None:
        return error(409, "no-run", f"no usable run exists for target {target_id}; run it first")
    if run["verdict"]["status"] == "inconclusive":
        return error(
            409,
            "inconclusive",
            "the latest usable run is inconclusive (the exploration hit its bounds or found nothing); "
            "no fix is drafted from it",
        )
    finding = pc.find_summary(run, key)
    if finding is None:
        return not_found("finding findingKey in the latest usable run")
    if finding["kind"] not in pc.NOTIFY_KINDS:
        return validation_error("findingKey", "draft-fix only covers trap and blocked findings")

    trace_rel = run.get("tracePath")
    trace: Any = None
    if trace_rel:
        try:
            trace = storage.read_trace_json(trace_rel)
        except storage.StorageError:
            trace = None
    presence = pc.close_control_presence(trace, finding)

    test_info: dict | None = None
    problem: dict | None = None
    if trace_rel and storage.resolve_stored(trace_rel).is_file():
        spec, failed = _generate_spec(store, target_id, trace_rel)
        if spec is not None:
            test_info = {"path": f"{storage.CODEGEN_DIR}/{target_id}/{spec.name}", "fileName": spec.name}
            # Requirement 43.2: the text itself, so the person can save it into the TabQuest checkout.
            # Requirement 43.5: a spec that vanished or cannot be read keeps the draft.
            try:
                if spec.stat().st_size <= MAX_SPEC_SOURCE_BYTES:
                    test_info["source"] = spec.read_text(encoding="utf-8")
                else:
                    test_info["sourceProblem"] = "the spec is too large to show here (over 64 KiB)"
            except UnicodeDecodeError:
                test_info["sourceProblem"] = "the spec is not UTF-8 text"
            except OSError:
                test_info["sourceProblem"] = "the spec file could not be read"
        elif failed is not None:
            problem = failed.body["error"]
    else:
        problem = {"code": "no-trace", "message": "the run's trace file is missing"}

    markdown = pc.build_fix_draft(
        target_url=target["url"],
        finding=finding,
        close_control=presence,
        regression_test=test_info["path"] if test_info else None,
        regression_problem=problem["message"] if problem else None,
        regression_source_problem=test_info.get("sourceProblem") if test_info else None,
    )
    out: dict[str, Any] = {
        "targetId": target_id,
        "findingKey": key,
        "kind": finding["kind"],
        "closeControl": presence,
        "markdown": markdown,
        "regressionTest": test_info,
        # Requirement 45: the Finding as issue text, for the person to copy into a tracker.
        "issue": pc.build_issue(
            target_url=target["url"],
            finding=finding,
            started_at=run.get("startedAt"),
            regression_file_name=test_info["fileName"] if test_info else None,
        ),
    }
    if problem is not None:
        out["regressionTestProblem"] = {"code": problem.get("code"), "message": scrub_text(str(problem.get("message", "")))}
    return ok(guard(out))


# --------------------------------------------------------------------------
# Gateway adapter
# --------------------------------------------------------------------------


@dataclass
class Route:
    """One route record for the gateway's ``RouteRegistry``. ``path`` is relative to
    ``/api/apps/tabquest-patrol``; ``handler`` is called as ``handler(request, ctx)``."""

    method: str
    path: str
    handler: Callable[..., Any]


def _json_response(resp: Response) -> Any:
    from aiohttp import web  # imported lazily: the gateway provides it

    return web.json_response(resp.body, status=resp.status)


async def _read_body(request: Any) -> Any:
    if not getattr(request, "can_read_body", True):
        return {}
    try:
        text = await request.text()
    except Exception:  # noqa: BLE001
        return None
    if not text.strip():
        return {}
    try:
        return json.loads(text)
    except ValueError:
        return _BAD_JSON


_BAD_JSON = object()


def _query(request: Any) -> dict:
    q = getattr(request, "query", None)
    if q is None:
        return {}
    return dict(q)


def _ensure_storage(ctx: Any) -> None:
    try:
        storage.storage_dir()
    except storage.StorageError:
        storage.bind(storage.resolve_storage_dir(ctx))


def _adapt(fn: Callable[..., Response], needs_body: bool, with_notifier: bool = False) -> Callable[[Any, Any], Any]:
    """Wrap ``fn(body, query)`` (or ``fn(body, query, notifier)``) as a gateway handler."""

    async def handler(request: Any, ctx: Any) -> Any:
        try:
            _ensure_storage(ctx)
        except storage.StorageError as exc:
            return _json_response(storage_failure(exc))
        body: Any = {}
        if needs_body:
            body = await _read_body(request)
            if body is _BAD_JSON:
                return _json_response(validation_error("body", "must be valid JSON"))
        if with_notifier:
            notifier = gateway_notifier(request, ctx)
            resp = await asyncio.to_thread(fn, body, _query(request), notifier)
        else:
            resp = await asyncio.to_thread(fn, body, _query(request))
        return _json_response(resp)

    return handler


def _remove_args(body: Any, query: dict) -> Any:
    if query.get("targetId"):
        return query["targetId"]
    return body.get("targetId") if isinstance(body, dict) else None


def _with_query_target(body: Any, query: dict) -> Any:
    """A body wins; otherwise a ``targetId`` query parameter stands in for it."""
    if body:
        return body
    return {"targetId": query["targetId"]} if query.get("targetId") else {}


def build_routes() -> list[Route]:
    """The route records for ``targets``, ``run``, ``report``, ``codegen``, ``draft-fix`` and ``state``."""
    return [
        Route("GET", "/targets", _adapt(lambda b, q: targets_list(), False)),
        Route("POST", "/targets", _adapt(lambda b, q: targets_add(b), True)),
        Route("DELETE", "/targets", _adapt(lambda b, q: targets_remove(_remove_args(b, q)), True)),
        Route("POST", "/run", _adapt(lambda b, q, n: run_targets(_with_query_target(b, q), n), True, with_notifier=True)),
        Route("GET", "/report", _adapt(lambda b, q: report(q.get("targetId")), False)),
        Route("POST", "/codegen", _adapt(lambda b, q: codegen(_with_query_target(b, q)), True)),
        Route("POST", "/draft-fix", _adapt(lambda b, q: draft_fix(b), True)),
        Route("GET", "/state", _adapt(lambda b, q: state_read(), False)),
        Route("POST", "/state", _adapt(lambda b, q: state_write(b), True)),
    ]
