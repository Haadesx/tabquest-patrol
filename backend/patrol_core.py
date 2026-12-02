"""Pure logic for TabQuest Patrol: identity, validation, verdicts, diffs, retention.

No file, network, process or clock access. Nothing here imports the gateway,
``app_hooks``, ``routes`` or ``storage``. Every validator returns a
:class:`Validation` and never raises, whatever it is given.

Trace text (titles, labels, explanations, containers) is untrusted data. This
module only copies it into results as plain strings and never interprets it.
"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass
from typing import Any, Literal, TypedDict
from urllib.parse import urlsplit

# --------------------------------------------------------------------------
# Constants and types
# --------------------------------------------------------------------------

STORE_SCHEMA_VERSION = 1
TRACE_SCHEMA = "tabquest.trace/v1"
MAX_GOAL_TEXT = 500
MAX_RUNS_PER_TARGET = 20
MAX_PREDICATE_DEPTH = 8

Key = Literal["Tab", "Shift+Tab", "Enter", "Space", "Escape"]
KEYS: tuple[str, ...] = ("Tab", "Shift+Tab", "Enter", "Space", "Escape")

FindingKind = Literal["trap", "blocked", "intentional-loop", "completed", "focus-lost"]
FINDING_KINDS: tuple[str, ...] = ("trap", "blocked", "intentional-loop", "completed", "focus-lost")

# Highest precedence first.
VERDICT_PRECEDENCE: tuple[str, ...] = ("trap", "blocked", "focus-lost", "completed", "intentional-loop")

VERDICT_STATUSES: tuple[str, ...] = (
    "trap",
    "blocked",
    "focus-lost",
    "intentional-loop",
    "completed",
    "inconclusive",
    "error",
    "not-run",
)
ERROR_REASONS: tuple[str, ...] = (
    "exit-code",
    "timeout",
    "trace-missing",
    "trace-invalid",
    "trace-too-large",
)

Predicate = dict  # {"type": "textVisible"|"urlMatches"|"focused"|"all"|"any", ...}


class ExploreBounds(TypedDict):
    maxMacroStates: int
    maxTabRing: int
    maxDepth: int
    timeoutMs: int


DEFAULT_BOUNDS: ExploreBounds = {
    "maxMacroStates": 40,
    "maxTabRing": 80,
    "maxDepth": 25,
    "timeoutMs": 90000,
}


class TaskFile(TypedDict):
    id: str
    title: str
    startUrl: str
    goal: Predicate
    keys: list[str]
    bounds: ExploreBounds


class Finding(TypedDict):
    kind: str
    container: str | None
    replay: list[str]
    explanation: str


class FindingSummary(TypedDict):
    kind: str
    container: str | None
    replay: list[str]
    explanation: str
    ordinal: int


Verdict = dict  # {"status": ..., "findings": [...], ...}
Target = dict  # {"targetId", "url", "taskRef", "createdAt"}
RunRecord = dict  # {"runId", "targetId", "startedAt", "exitCode", "verdict", "tracePath", ...}
Store = dict  # {"schemaVersion", "state", "targets", "runs"}
StoreDiff = dict  # {"targetId", "hasPreviousRun", "baseline", "entries"}


@dataclass(frozen=True)
class Validation:
    """Outcome of a validator. ``field`` names the failing field when not ok."""

    ok: bool
    value: Any = None
    field: str = ""
    message: str = ""


def _ok(value: Any) -> Validation:
    return Validation(True, value)


def _fail(field: str, message: str) -> Validation:
    return Validation(False, None, field, message)


# --------------------------------------------------------------------------
# Finding identity
# --------------------------------------------------------------------------


def finding_key(kind: str, container: str | None, replay: list[str], ordinal: int) -> str:
    """Identity key of a Finding: kind, container, replay keys and ordinal."""
    # null and "" are different containers: "" gets a marker, null gets nothing.
    part = "" if container is None else "=" + container
    return f"{kind}\x00{part}\x00{','.join(replay)}\x00{ordinal}"


def assign_ordinals(findings: list[Finding]) -> list[FindingSummary]:
    """Number Findings sharing (kind, container, replay), in input order, from 0."""
    seen: dict[tuple[str, str | None, tuple[str, ...]], int] = {}
    out: list[FindingSummary] = []
    for f in findings:
        group = (f["kind"], f["container"], tuple(f["replay"]))
        ordinal = seen.get(group, 0)
        seen[group] = ordinal + 1
        out.append(
            {
                "kind": f["kind"],
                "container": f["container"],
                "replay": list(f["replay"]),
                "explanation": f["explanation"],
                "ordinal": ordinal,
            }
        )
    return out


def summary_key(summary: dict) -> str:
    return finding_key(summary["kind"], summary["container"], summary["replay"], summary["ordinal"])


# --------------------------------------------------------------------------
# Trace validation
# --------------------------------------------------------------------------


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _validate_finding(value: Any, path: str) -> Validation:
    if not isinstance(value, dict):
        return _fail(path, "must be an object")
    kind = value.get("kind")
    if not isinstance(kind, str) or kind not in FINDING_KINDS:
        return _fail(f"{path}.kind", "must be one of " + ", ".join(FINDING_KINDS))
    container = value.get("container")
    if container is not None and not isinstance(container, str):
        return _fail(f"{path}.container", "must be a string or null")
    replay = value.get("replay")
    if not isinstance(replay, list):
        return _fail(f"{path}.replay", "must be an array of keys")
    for i, k in enumerate(replay):
        if not isinstance(k, str) or k not in KEYS:
            return _fail(f"{path}.replay[{i}]", "must be one of " + ", ".join(KEYS))
    explanation = value.get("explanation")
    if not isinstance(explanation, str):
        return _fail(f"{path}.explanation", "must be a string")
    return _ok(
        {"kind": kind, "container": container, "replay": list(replay), "explanation": explanation}
    )


def validate_trace(value: Any) -> Validation:
    """Check a parsed ``tabquest.trace/v1`` trace. The value is a normalised view."""
    try:
        if not isinstance(value, dict):
            return _fail("trace", "must be an object")
        if value.get("schema") != TRACE_SCHEMA:
            return _fail("schema", f"must be {TRACE_SCHEMA!r}")
        findings = value.get("findings")
        if not isinstance(findings, list):
            return _fail("findings", "must be an array")
        stats = value.get("stats")
        if not isinstance(stats, dict):
            return _fail("stats", "must be an object")
        if not isinstance(stats.get("truncated"), bool):
            return _fail("stats.truncated", "must be a boolean")
        clean: list[Finding] = []
        for i, f in enumerate(findings):
            r = _validate_finding(f, f"findings[{i}]")
            if not r.ok:
                return r
            clean.append(r.value)
        return _ok({"truncated": stats["truncated"], "findings": clean})
    except Exception as exc:  # noqa: BLE001 - validators never raise
        return _fail("trace", f"unreadable: {type(exc).__name__}")


# --------------------------------------------------------------------------
# Task file validation and generation
# --------------------------------------------------------------------------

_ID_RE = re.compile(r"^[a-z0-9-]+$")


def _validate_predicate(value: Any, path: str, depth: int = 0) -> Validation:
    if depth > MAX_PREDICATE_DEPTH:
        return _fail(path, "is nested too deeply")
    if not isinstance(value, dict):
        return _fail(path, "must be an object")
    ptype = value.get("type")
    if ptype == "textVisible":
        if not isinstance(value.get("text"), str):
            return _fail(f"{path}.text", "must be a string")
    elif ptype == "urlMatches":
        if not isinstance(value.get("pattern"), str):
            return _fail(f"{path}.pattern", "must be a string")
    elif ptype == "focused":
        if not isinstance(value.get("role"), str):
            return _fail(f"{path}.role", "must be a string")
        if not isinstance(value.get("name"), str):
            return _fail(f"{path}.name", "must be a string")
    elif ptype in ("all", "any"):
        parts = value.get("of")
        if not isinstance(parts, list):
            return _fail(f"{path}.of", "must be an array")
        for i, p in enumerate(parts):
            r = _validate_predicate(p, f"{path}.of[{i}]", depth + 1)
            if not r.ok:
                return r
    else:
        return _fail(f"{path}.type", "must be textVisible, urlMatches, focused, all or any")
    return _ok(value)


def _validate_bounds(value: Any, path: str) -> Validation:
    if not isinstance(value, dict):
        return _fail(path, "must be an object")
    for name in ("maxMacroStates", "maxTabRing", "maxDepth", "timeoutMs"):
        v = value.get(name)
        if not _is_int(v) or v < 1:
            return _fail(f"{path}.{name}", "must be an integer of at least 1")
    return _ok(value)


def validate_task_file(value: Any) -> Validation:
    """Check ``id``, ``title``, ``startUrl``, ``goal``, ``keys`` and ``bounds``."""
    try:
        if not isinstance(value, dict):
            return _fail("task", "must be an object")
        tid = value.get("id")
        if not isinstance(tid, str) or not _ID_RE.match(tid):
            return _fail("id", "must be lowercase letters, digits and hyphens")
        if not isinstance(value.get("title"), str):
            return _fail("title", "must be a string")
        start = value.get("startUrl")
        if not isinstance(start, str) or not start:
            return _fail("startUrl", "must be a non-empty string")
        r = _validate_predicate(value.get("goal"), "goal")
        if not r.ok:
            return r
        keys = value.get("keys")
        if not isinstance(keys, list) or not keys:
            return _fail("keys", "must be a non-empty array")
        for i, k in enumerate(keys):
            if not isinstance(k, str) or k not in KEYS:
                return _fail(f"keys[{i}]", "must be one of " + ", ".join(KEYS))
        if len(set(keys)) != len(keys):
            return _fail("keys", "must not repeat a key")
        r = _validate_bounds(value.get("bounds"), "bounds")
        if not r.ok:
            return r
        return _ok(value)
    except Exception as exc:  # noqa: BLE001
        return _fail("task", f"unreadable: {type(exc).__name__}")


def validate_goal_text(goal_text: Any) -> Validation:
    if not isinstance(goal_text, str):
        return _fail("goalText", "must be a string")
    if len(goal_text) == 0:
        return _fail("goalText", "must not be empty")
    if len(goal_text) > MAX_GOAL_TEXT:
        return _fail("goalText", f"must be at most {MAX_GOAL_TEXT} characters")
    return _ok(goal_text)


def generate_task_file(task_id: str, url: str, goal_text: str) -> Validation:
    """Build a Task_File: ``textVisible`` goal, the five keys and default bounds."""
    try:
        r = validate_goal_text(goal_text)
        if not r.ok:
            return r
        if not isinstance(task_id, str) or not _ID_RE.match(task_id):
            return _fail("id", "must be lowercase letters, digits and hyphens")
        if not is_http_url(url):
            return _fail("url", "must be an http or https URL")
        task: TaskFile = {
            "id": task_id,
            "title": f"Patrol: {goal_text}"[:120],
            "startUrl": url,
            "goal": {"type": "textVisible", "text": goal_text},
            "keys": list(KEYS),
            "bounds": dict(DEFAULT_BOUNDS),  # type: ignore[typeddict-item]
        }
        return _ok(task)
    except Exception as exc:  # noqa: BLE001
        return _fail("task", f"unreadable: {type(exc).__name__}")


# --------------------------------------------------------------------------
# URL, id, Store, retention
# --------------------------------------------------------------------------

_BAD_URL_CHARS = re.compile(r"[\s\x00-\x1f\x7f]")


def is_http_url(value: Any) -> bool:
    """True only for a URL with scheme ``http`` or ``https`` and a host."""
    try:
        if not isinstance(value, str) or not value or _BAD_URL_CHARS.search(value):
            return False
        parts = urlsplit(value)
        if parts.scheme not in ("http", "https"):
            return False
        return bool(parts.hostname)
    except Exception:  # noqa: BLE001
        return False


def generate_target_id(random_hex: str) -> str:
    """``t-<hex>`` with only lowercase letters, digits and hyphens.

    The randomness source is passed in so this module stays pure.
    """
    cleaned = "".join(c for c in str(random_hex).lower() if c in "0123456789abcdefghijklmnopqrstuvwxyz")
    return "t-" + (cleaned[:16] or "0")


def empty_store() -> Store:
    return {
        "schemaVersion": STORE_SCHEMA_VERSION,
        "state": {"tabquestHome": None},
        "targets": [],
        "runs": {},
    }


def _validate_verdict(value: Any, path: str) -> Validation:
    if not isinstance(value, dict):
        return _fail(path, "must be an object")
    status = value.get("status")
    if not isinstance(status, str) or status not in VERDICT_STATUSES:
        return _fail(f"{path}.status", "must be a known verdict status")
    if status == "not-run":
        return _ok(value)
    if status == "error":
        if value.get("reason") not in ERROR_REASONS:
            return _fail(f"{path}.reason", "must be a known error reason")
        if not isinstance(value.get("message", ""), str):
            return _fail(f"{path}.message", "must be a string")
        return _ok(value)
    findings = value.get("findings")
    if not isinstance(findings, list):
        return _fail(f"{path}.findings", "must be an array")
    for i, f in enumerate(findings):
        r = _validate_finding(f, f"{path}.findings[{i}]")
        if not r.ok:
            return r
        if not _is_int(f.get("ordinal")) or f["ordinal"] < 0:
            return _fail(f"{path}.findings[{i}].ordinal", "must be a non-negative integer")
    return _ok(value)


def _validate_run(value: Any, path: str) -> Validation:
    if not isinstance(value, dict):
        return _fail(path, "must be an object")
    for name in ("runId", "targetId"):
        v = value.get(name)
        if not isinstance(v, str) or not _ID_RE.match(v):
            return _fail(f"{path}.{name}", "must be lowercase letters, digits and hyphens")
    if not isinstance(value.get("startedAt"), str):
        return _fail(f"{path}.startedAt", "must be a string")
    ec = value.get("exitCode")
    if ec is not None and not _is_int(ec):
        return _fail(f"{path}.exitCode", "must be an integer or null")
    tp = value.get("tracePath")
    if tp is not None and not isinstance(tp, str):
        return _fail(f"{path}.tracePath", "must be a string or null")
    return _validate_verdict(value.get("verdict"), f"{path}.verdict")


def validate_store(value: Any) -> Validation:
    """Check a parsed Store. A newer schema version is refused, naming the version."""
    try:
        if not isinstance(value, dict):
            return _fail("store", "must be an object")
        version = value.get("schemaVersion")
        if not _is_int(version):
            return _fail("schemaVersion", "must be an integer")
        if version > STORE_SCHEMA_VERSION:
            return _fail(
                "schemaVersion",
                f"store schema version {version} is newer than the supported version "
                f"{STORE_SCHEMA_VERSION}",
            )
        if version < 1:
            return _fail("schemaVersion", "must be at least 1")
        state = value.get("state")
        if not isinstance(state, dict):
            return _fail("state", "must be an object")
        home = state.get("tabquestHome")
        if home is not None and not isinstance(home, str):
            return _fail("state.tabquestHome", "must be a string or null")
        targets = value.get("targets")
        if not isinstance(targets, list):
            return _fail("targets", "must be an array")
        ids: set[str] = set()
        for i, t in enumerate(targets):
            p = f"targets[{i}]"
            if not isinstance(t, dict):
                return _fail(p, "must be an object")
            tid = t.get("targetId")
            if not isinstance(tid, str) or not _ID_RE.match(tid):
                return _fail(f"{p}.targetId", "must be lowercase letters, digits and hyphens")
            if tid in ids:
                return _fail(f"{p}.targetId", "must be unique")
            ids.add(tid)
            if not is_http_url(t.get("url")):
                return _fail(f"{p}.url", "must be an http or https URL")
            ref = t.get("taskRef")
            if (
                not isinstance(ref, dict)
                or ref.get("kind") not in ("generated", "provided")
                or not isinstance(ref.get("taskPath"), str)
            ):
                return _fail(f"{p}.taskRef", "must be {kind, taskPath}")
            if not isinstance(t.get("createdAt"), str):
                return _fail(f"{p}.createdAt", "must be a string")
        runs = value.get("runs")
        if not isinstance(runs, dict):
            return _fail("runs", "must be an object")
        for tid, lst in runs.items():
            if not isinstance(lst, list):
                return _fail(f"runs.{tid}", "must be an array")
            for i, run in enumerate(lst):
                r = _validate_run(run, f"runs.{tid}[{i}]")
                if not r.ok:
                    return r
        return _ok(value)
    except Exception as exc:  # noqa: BLE001
        return _fail("store", f"unreadable: {type(exc).__name__}")


def apply_retention(runs: list, max_runs: int = MAX_RUNS_PER_TARGET) -> tuple[list, list]:
    """Return ``(kept, dropped)``. The newest ``max_runs`` stay in original order."""
    if max_runs < 0:
        max_runs = 0
    if len(runs) <= max_runs:
        return list(runs), []
    cut = len(runs) - max_runs
    return list(runs[cut:]), list(runs[:cut])


# --------------------------------------------------------------------------
# Verdicts
# --------------------------------------------------------------------------


def summarise(value: Any) -> Validation:
    """Validate a trace, then return its Verdict as ``Validation.value``. Never raises.

    Precedence: trap > blocked > focus-lost > completed > intentional-loop.
    A truncated trace, or a trace with no Findings, is ``inconclusive``. The
    ``kind`` of a Finding is copied as given and never synthesised.
    """
    try:
        r = validate_trace(value)
        if not r.ok:
            return r
        trace = r.value
        summaries = assign_ordinals(trace["findings"])
        if trace["truncated"]:
            return _ok({"status": "inconclusive", "reason": "truncated", "findings": summaries})
        if not summaries:
            return _ok({"status": "inconclusive", "reason": "no-findings", "findings": []})
        present = {s["kind"] for s in summaries}
        for kind in VERDICT_PRECEDENCE:
            if kind in present:
                return _ok({"status": kind, "findings": summaries})
        return _fail("findings", "no known finding kind")  # unreachable after validation
    except Exception as exc:  # noqa: BLE001
        return _fail("trace", f"unreadable: {type(exc).__name__}")


def error_verdict(reason: str, message: str, exit_code: int | None = None) -> Verdict:
    return {"status": "error", "reason": reason, "exitCode": exit_code, "message": message}


def not_run_verdict() -> Verdict:
    return {"status": "not-run"}


# --------------------------------------------------------------------------
# Diff
# --------------------------------------------------------------------------


def _canonical_summaries(run: dict | None) -> list[FindingSummary]:
    """Findings of a Run with ordinals recomputed after an order-free sort."""
    if not isinstance(run, dict):
        return []
    verdict = run.get("verdict")
    raw = verdict.get("findings") if isinstance(verdict, dict) else None
    if not isinstance(raw, list):
        return []
    findings: list[Finding] = []
    for f in raw:
        if not _validate_finding(f, "f").ok:
            continue
        findings.append(
            {
                "kind": f["kind"],
                "container": f["container"],
                "replay": list(f["replay"]),
                "explanation": f["explanation"],
            }
        )
    findings.sort(
        key=lambda f: (
            f["kind"],
            f["container"] is not None,
            f["container"] or "",
            ",".join(f["replay"]),
            f["explanation"],
        )
    )
    return assign_ordinals(findings)


def diff_runs(earlier: RunRecord | None, later: RunRecord) -> StoreDiff:
    """Classify Findings as new, fixed or unchanged by identity key."""
    new_items = {summary_key(s): s for s in _canonical_summaries(later)}
    has_previous = earlier is not None
    old_items = {summary_key(s): s for s in _canonical_summaries(earlier)} if has_previous else {}
    entries: list[dict] = []
    for key, s in new_items.items():
        entries.append({"status": "unchanged" if key in old_items else "new", "key": key, "finding": s})
    for key, s in old_items.items():
        if key not in new_items:
            entries.append({"status": "fixed", "key": key, "finding": s})
    entries.sort(
        key=lambda e: (
            e["status"],
            e["finding"]["kind"],
            e["finding"]["container"] is not None,
            e["finding"]["container"] or "",
            ",".join(e["finding"]["replay"]),
            e["finding"]["ordinal"],
        )
    )
    target_id = later.get("targetId") if isinstance(later, dict) else None
    return {
        "targetId": target_id,
        "hasPreviousRun": has_previous,
        "baseline": not has_previous,
        "entries": entries,
    }


def deep_copy(value: Any) -> Any:
    return copy.deepcopy(value)


