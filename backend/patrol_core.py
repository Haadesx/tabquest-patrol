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


# TabQuest CLI exit codes (packages/cli/src/traces.ts): 0 clean, 1 trap/blocked, 2 usage error or crash,
# 3 truncated without a trap or blocked finding. 0, 1 and 3 come with a trace (Requirement 19).
TRACE_EXIT_CODES: frozenset[int] = frozenset({0, 1, 3})
BLOCKING_KINDS: tuple[str, ...] = ("trap", "blocked")


def cli_exit_carries_trace(code: Any) -> bool:
    """True when the CLI wrote a trace with this exit code, so the trace must be parsed."""
    return _is_int(code) and code in TRACE_EXIT_CODES


def cli_exit_code_for(trace: dict) -> int:
    """The exit code the TabQuest CLI gives a trace (mirror of ``exitCodeFor`` in the CLI)."""
    if any(f.get("kind") in BLOCKING_KINDS for f in trace.get("findings", [])):
        return 1
    return 3 if trace.get("stats", {}).get("truncated") is True else 0


TASK_LABEL_MAX = 80
_TASK_SUFFIX = re.compile(r"(\.task)?\.json$", re.I)


def task_label(kind: Any, task_name: Any, goal_text: Any = None) -> str:
    """A one-line label naming a Target's task (Requirement 20). Never empty, at most 80 characters."""
    if kind == "generated":
        label = plain_line(goal_text, TASK_LABEL_MAX) if isinstance(goal_text, str) else ""
        return label or "goal task"
    name = plain_line(task_name, 10_000)
    stem = _TASK_SUFFIX.sub("", name).strip()
    return clip(stem or name, TASK_LABEL_MAX) or "task"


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


def report_diff(earlier: RunRecord | None, later: RunRecord) -> StoreDiff:
    """``diff_runs`` for the report: a truncated later run fixes nothing (Requirement 22).

    A Finding absent from a truncated run was not reached, so it is ``unseen``, not ``fixed``.
    """
    d = diff_runs(earlier, later)
    if is_truncated(later):
        for e in d["entries"]:
            if e["status"] == "fixed":
                e["status"] = "unseen"
    return d

def deep_copy(value: Any) -> Any:
    return copy.deepcopy(value)


def run_history(runs: Any) -> list[dict]:
    """Requirement 44: one entry per stored Run, newest first, with its change.

    A usable Run's change is ``report_diff`` against the latest earlier usable Run
    (``baseline`` when there is none); an ``error`` or ``not-run`` Run has none.
    """
    if not isinstance(runs, list):
        return []
    out: list[dict] = []
    previous: RunRecord | None = None
    for run in runs:
        if not isinstance(run, dict):
            continue
        verdict = run.get("verdict") if isinstance(run.get("verdict"), dict) else {}
        findings = verdict.get("findings") if isinstance(verdict.get("findings"), list) else []
        change: dict | None = None
        if is_usable(run):
            counts = {"new": 0, "fixed": 0, "unchanged": 0, "unseen": 0}
            for e in report_diff(previous, run)["entries"]:
                counts[e["status"]] += 1
            change = {"baseline": previous is None, **counts}
            previous = run
        out.append(
            {
                "runId": run.get("runId"),
                "startedAt": run.get("startedAt"),
                "status": _status(run),
                "exitCode": run.get("exitCode"),
                "findingCount": len(findings),
                "change": change,
            }
        )
    out.reverse()
    return out


# --------------------------------------------------------------------------
# v1.1: regression notifications
# --------------------------------------------------------------------------

NOTIFY_KINDS: tuple[str, ...] = ("trap", "blocked")
UNUSABLE_STATUSES: tuple[str, ...] = ("error", "not-run")
MAX_NOTE_TITLE = 200
MAX_NOTE_BODY = 2000
MAX_QUOTED_TEXT = 300

BOUNDED_AUDIT_SENTENCE = (
    "From a bounded keyboard audit (Tab, Shift+Tab, Enter, Space, Escape). "
    "It is not a compliance check."
)

NotificationPlan = dict  # {"type": "none"|"regression"|"inconclusive", "alerts": [...]}


def _status(run: Any) -> str | None:
    verdict = run.get("verdict") if isinstance(run, dict) else None
    status = verdict.get("status") if isinstance(verdict, dict) else None
    return status if isinstance(status, str) else None


def is_usable(run: Any) -> bool:
    """A Run whose Verdict is neither ``error`` nor ``not-run``."""
    status = _status(run)
    return status is not None and status not in UNUSABLE_STATUSES


def is_truncated(run: Any) -> bool:
    """A Run summarised from a Truncated_Trace."""
    if _status(run) != "inconclusive":
        return False
    return run["verdict"].get("reason") == "truncated"


def previous_usable(runs: Any) -> RunRecord | None:
    """The latest usable Run in ``runs`` (oldest first), or ``None``."""
    if not isinstance(runs, list):
        return None
    for run in reversed(runs):
        if is_usable(run):
            return run
    return None


def plan_notifications(previous: RunRecord | None, latest: RunRecord) -> NotificationPlan:
    """Decide what a just-recorded Run notifies, from it and its Previous_Usable_Run.

    - an unusable latest Run (``error``/``not-run``) or a baseline (no previous): nothing;
    - a truncated latest Run: one ``inconclusive`` notice, unless the previous Run was
      truncated too; never a trap or blocked alert;
    - otherwise one alert per ``new`` Run_Diff entry of kind ``trap`` or ``blocked``.
    """
    none: NotificationPlan = {"type": "none", "alerts": []}
    if previous is not None and not is_usable(previous):
        previous = None
    if not is_usable(latest) or previous is None:
        return none
    if is_truncated(latest):
        return none if is_truncated(previous) else {"type": "inconclusive", "alerts": []}
    diff = diff_runs(previous, latest)
    alerts = [
        {**e["finding"], "key": e["key"]}
        for e in diff["entries"]
        if e["status"] == "new" and e["finding"]["kind"] in NOTIFY_KINDS
    ]
    return {"type": "regression" if alerts else "none", "alerts": alerts}


_CONTROL_RUN = re.compile(r"[\x00-\x1f\x7f\u0085\u2028\u2029\s]+")


def plain_line(text: Any, limit: int = MAX_QUOTED_TEXT) -> str:
    """Untrusted text on one line: control characters and line breaks become one space."""
    s = _CONTROL_RUN.sub(" ", str(text if text is not None else "")).strip()
    return clip(s, limit)


def clip(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "\u2026"


def _keys_text(replay: list[str]) -> str:
    return ", ".join(replay) if replay else "none recorded"


_KIND_TITLE = {"trap": "New keyboard trap", "blocked": "New blocked goal"}


def notification_messages(target_url: str, run: RunRecord, plan: NotificationPlan) -> list[dict]:
    """The Crew notifications for a plan: ``[{"title", "body", "meta"}]``."""
    url = plain_line(target_url, 120)
    target_id = run.get("targetId") if isinstance(run, dict) else None
    run_id = run.get("runId") if isinstance(run, dict) else None
    base_meta = {"app": "tabquest-patrol", "targetId": target_id, "runId": run_id, "url": target_url}
    notes: list[dict] = []
    if plan.get("type") == "inconclusive":
        body = (
            "The exploration hit its bounds and the result is inconclusive. "
            "A truncated trace never yields a trap verdict, so no trap or blocked alert was raised.\n"
            + BOUNDED_AUDIT_SENTENCE
        )
        notes.append(
            {
                "title": clip(f"Inconclusive patrol at {url}", MAX_NOTE_TITLE),
                "body": clip(body, MAX_NOTE_BODY),
                "meta": {**base_meta, "kind": "inconclusive", "findingKey": None},
            }
        )
        return notes
    for alert in plan.get("alerts", []):
        kind = alert["kind"]
        container = alert["container"]
        lines = [
            f"Kind: {kind}",
            f"Container: {plain_line(container) if container is not None else 'none'}",
            f"What the CLI saw: {plain_line(alert['explanation'])}",
            f"Replay keys: {_keys_text(alert['replay'])}",
            BOUNDED_AUDIT_SENTENCE,
        ]
        notes.append(
            {
                "title": clip(f"{_KIND_TITLE.get(kind, 'New finding')} at {url}", MAX_NOTE_TITLE),
                "body": clip("\n".join(lines), MAX_NOTE_BODY),
                "meta": {**base_meta, "kind": kind, "findingKey": alert["key"]},
            }
        )
    return notes


# --------------------------------------------------------------------------
# v1.1: draft fix
# --------------------------------------------------------------------------

CLOSE_PRESENCE: tuple[str, ...] = ("native-button", "non-native", "absent", "unknown")
_CLOSE_NAME = re.compile(r"(\b(close|dismiss|cancel)\b|^\s*[\u00d7\u2715\u2716xX]\s*$)", re.I)


def find_summary(run: RunRecord | None, key: Any) -> FindingSummary | None:
    """The Finding of ``run`` whose Run_Diff key is ``key`` (canonical ordinals)."""
    if not isinstance(key, str):
        return None
    for s in _canonical_summaries(run):
        if summary_key(s) == key:
            return s
    return None


def close_control_presence(trace: Any, finding: dict) -> str:
    """What the Trace's focus positions say about a close control in the Finding's container."""
    try:
        if not isinstance(trace, dict) or not isinstance(finding, dict):
            return "unknown"
        nodes = trace.get("nodes")
        if not isinstance(nodes, dict):
            return "unknown"
        container = finding.get("container")
        wanted: set[str] = set()
        raw = trace.get("findings")
        for f in raw if isinstance(raw, list) else []:
            if (
                isinstance(f, dict)
                and f.get("kind") == finding.get("kind")
                and f.get("container") == container
                and f.get("replay") == finding.get("replay")
                and isinstance(f.get("nodes"), list)
            ):
                wanted.update(n for n in f["nodes"] if isinstance(n, str))
        focuses: list[dict] = []
        for node_id, node in nodes.items():
            focus = node.get("focus") if isinstance(node, dict) else None
            if not isinstance(focus, dict):
                continue
            in_container = container is not None and focus.get("inDialog") == container
            if node_id in wanted or in_container:
                focuses.append(focus)
        if not focuses:
            return "unknown"
        found_non_native = False
        for focus in focuses:
            name = focus.get("name")
            if isinstance(name, str) and _CLOSE_NAME.search(name):
                if focus.get("tag") == "button":
                    return "native-button"
                found_non_native = True
        return "non-native" if found_non_native else "absent"
    except Exception:  # noqa: BLE001 - trace data is untrusted; never raise
        return "unknown"


_MD_SPECIAL = re.compile(r"([\\`*_{}\[\]()<>#!|~])")


def md_text(text: Any, limit: int = MAX_QUOTED_TEXT) -> str:
    """Untrusted text for Markdown: one line, clipped, punctuation escaped."""
    return _MD_SPECIAL.sub(r"\\\1", plain_line(text, limit))


MAX_LINK_URL = 200
_NOT_IN_AUTOLINK = re.compile(r"[<>`\\]")
_CHAR_REFERENCE = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#[xX][0-9A-Fa-f]+);")


def md_url(url: Any) -> str:
    """A Target URL for Markdown (Requirements 16.14 and 45.7, issue #48).

    A Linkable_URL becomes the CommonMark autolink ``<url>``: no backslash escape or other inline
    syntax applies inside it, so the link is the URL as typed. Anything else goes through ``md_text``.
    """
    if (
        is_http_url(url)
        and len(url) <= MAX_LINK_URL
        and not _NOT_IN_AUTOLINK.search(url)
        and not _CHAR_REFERENCE.search(url)
    ):
        return f"<{url}>"
    return md_text(url, MAX_LINK_URL)


_NO_CONTAINER_SENTENCE = "Not looked for: the finding has no container."

_PRESENCE_SENTENCE = {
    "native-button": (
        "The trace reached a close control that is a native `<button>`, yet no key left the "
        "container, so its keyboard activation does not close it."
    ),
    "non-native": (
        "The trace reached a close control that is not a native `<button>` (its tag is "
        "something else), and no key left the container."
    ),
    "absent": "The trace reached no close control in the container by keyboard.",
    "unknown": "The trace has no focus data for this finding, so a close control could not be checked.",
}

_ESCAPE_SNIPPET = """```js
// Remember the opener, open the modal, and return focus to the opener on close.
const opener = document.activeElement;
dialog.showModal();
dialog.addEventListener('close', () => opener?.focus());
// A native modal dialog closes on Escape by itself (the 'cancel' event).
```"""

_BUTTON_SNIPPET = """```html
<button type="button" aria-label="Close" onclick="this.closest('dialog').close()">
  <span aria-hidden="true">&times;</span>
</button>
```"""

_DIALOG_SNIPPET = """```html
<dialog id="the-dialog" aria-labelledby="the-dialog-title">
  <h2 id="the-dialog-title">Dialog title</h2>
  ...
</dialog>
<script>document.getElementById('the-dialog').showModal()</script>
```"""

_DIV_SNIPPET = """```html
<!-- Before: no keyboard user can activate this -->
<div class="btn" onclick="submit()">Place order</div>
<!-- After -->
<button type="button" onclick="submit()">Place order</button>
```"""


MAX_ISSUE_TITLE = 120


def _key_steps(replay: list[str]) -> list[str]:
    """One step per run of equal consecutive keys, numbered from 2 (step 1 opens the page)."""
    runs: list[list] = []
    for k in replay:
        if runs and runs[-1][0] == k:
            runs[-1][1] += 1
        else:
            runs.append([k, 1])
    return [
        f"{i}. Press `{k}`." if n == 1 else f"{i}. Press `{k}` {n} times."
        for i, (k, n) in enumerate(runs, 2)
    ]


def build_issue(
    *,
    target_url: str,
    finding: dict,
    started_at: Any,
    regression_file_name: str | None,
) -> dict:
    """Issue title and Markdown body for one ``trap`` or ``blocked`` Finding (Requirement 45). Pure."""
    kind = finding.get("kind")
    container = finding.get("container")
    replay = [k for k in finding.get("replay") or [] if k in KEYS]
    heading = "Keyboard trap" if kind == "trap" else "Blocked goal"
    where = f" in \u201c{plain_line(container, MAX_ISSUE_TITLE)}\u201d" if container is not None else ""
    title = clip(f"{heading}{where} on {plain_line(target_url, 200)}", MAX_ISSUE_TITLE)

    quoted = f"\u201c{md_text(container)}\u201d" if container is not None else None
    url_md = md_url(target_url)
    out = [
        f"Found by TabQuest Patrol with the keys Tab, Shift+Tab, Enter, Space and Escape, "
        f"in the run started {md_text(started_at, 40)}.",
        "",
        "## Steps to reproduce",
        "",
        f"1. Open {url_md}.",
    ]
    if replay:
        out += _key_steps(replay)
    else:
        out.append(
            "2. No replay keys were recorded for this finding. From the start of the page, use Tab, "
            "Shift+Tab, Enter, Space and Escape."
        )
    out += ["", "## Expected", ""]
    if kind == "trap":
        area = quoted if quoted is not None else "the area where focus is held"
        out.append(
            f"Focus can leave {area} by keyboard: Escape closes it or Tab moves on, and focus returns "
            "to the control that opened it (WCAG 2.1.2 No Keyboard Trap)."
        )
    else:
        out.append("The goal of the task can be reached and operated with the keyboard alone (WCAG 2.1.1 Keyboard).")
    out += ["", "## Actual", ""]
    if kind == "trap":
        area = quoted if quoted is not None else "one area of the page"
        out.append(f"Focus stays inside {area}: no key the audit pressed moved it out.")
    else:
        inside = f" The finding is in {quoted}." if quoted is not None else ""
        out.append(f"The keyboard did not reach the goal.{inside}")
    out.append(f"What the audit saw (quoted from the page as data): {md_text(finding.get('explanation'))}")
    out += ["", "## Regression test", ""]
    if regression_file_name:
        name = plain_line(regression_file_name, 200).replace("`", "'")
        out.append(
            f"TabQuest generated `{name}`. It fails while the problem is on the page and passes once it is "
            "fixed; the Draft fix in the Patrol log says how to run it."
        )
    else:
        out.append("No regression test was generated for this finding.")
    out += ["", f"_{BOUNDED_AUDIT_SENTENCE}_", ""]
    return {"title": title, "body": "\n".join(out)}


def build_fix_draft(
    *,
    target_url: str,
    finding: dict,
    close_control: str,
    regression_test: str | None,
    regression_problem: str | None = None,
    regression_source_problem: str | None = None,
) -> str:
    """Markdown fix suggestion for one ``trap`` or ``blocked`` Finding. Pure.

    ``regression_source_problem`` is why the dialog does not show the spec's text; ``None`` means
    it does (Requirement 43.6).
    """
    kind = finding.get("kind")
    container = finding.get("container")
    replay = [k for k in finding.get("replay") or [] if k in KEYS]
    where = f"\u201c{md_text(container)}\u201d" if container is not None else "no named container"
    keys_md = " \u2192 ".join(f"`{k}`" for k in replay) if replay else "none recorded"
    presence = close_control if close_control in CLOSE_PRESENCE else "unknown"
    heading = "keyboard trap" if kind == "trap" else "blocked goal"

    out: list[str] = [
        f"# Draft fix: {heading} in {where}" if container is not None else f"# Draft fix: {heading}",
        "",
        f"- Target: {md_url(target_url)}",
        f"- Finding kind: `{kind}`",
        f"- Container: {where}",
        f"- Replay keys: {keys_md}",
        f"- What the CLI saw (quoted as data): {md_text(finding.get('explanation'))}",
        f"- Close control: {_PRESENCE_SENTENCE[presence] if container is not None else _NO_CONTAINER_SENTENCE}",
        "",
        "## Suggested fix",
        "",
    ]
    steps: list[str] = []
    if kind == "trap":
        steps.append("**Escape closes the container and focus returns to the element that opened it.**\n\n" + _ESCAPE_SNIPPET)
        steps.append(
            "**The close control is a real button with a name**, reachable by Tab and operable "
            "with Enter and Space.\n\n" + _BUTTON_SNIPPET
        )
        steps.append(
            "**Use the native modal dialog** (`dialog.showModal()`) instead of a hand-made overlay. "
            "It keeps focus inside while open and closes on Escape.\n\n" + _DIALOG_SNIPPET
        )
        steps.append("**Bind no action to a `<div>` click handler.** Use `<button>` or `<a href>`.\n\n" + _DIV_SNIPPET)
    else:
        steps.append(
            "**Make the control that reaches the goal a real `<button>` or `<a href>`**, so Tab reaches "
            "it and Enter and Space activate it. Bind no action to a `<div>` click handler.\n\n" + _DIV_SNIPPET
        )
        steps.append(
            "**Do not remove it from the Tab order** (no `tabindex=\"-1\"`, no `inert` or `aria-hidden` "
            "on a visible control)."
        )
        if container is not None:
            steps.append(
                "**If the container is a modal**, use the native `dialog.showModal()`, let Escape close it "
                "and return focus to its opener, and give it a real `<button aria-label=\"Close\">`.\n\n"
                + _BUTTON_SNIPPET
            )
    for i, step in enumerate(steps, 1):
        out.append(f"{i}. {step}")
        out.append("")
    out += ["## Verify", ""]
    if replay and container is not None:
        check = f"Replay the keys {keys_md} and check that focus now leaves the container or reaches the goal."
    elif replay:
        check = f"Replay the keys {keys_md} and check that focus now reaches the goal."
    else:
        goal = "leave the container and reach the goal" if container is not None else "reach the goal"
        check = (
            "The trace recorded no replay keys for this finding. From the start of the page, use "
            f"Tab, Shift+Tab, Enter, Space and Escape, and check that focus can {goal}."
        )
    out.append(f"- {check}")
    if regression_test:
        safe_path = plain_line(regression_test, 200).replace("`", "'")
        name = safe_path.replace("\\", "/").rsplit("/", 1)[-1]
        if regression_source_problem is None:
            shown = "The Draft fix dialog shows its text. To run it:"
            save = f"  1. Save it as `tests/generated/{name}` in the TabQuest checkout that TABQUEST_HOME points at."
        else:
            shown = (
                f"The Draft fix dialog does not show its text: {md_text(regression_source_problem)}. To run it:"
            )
            save = (
                f"  1. Copy that file to `tests/generated/{name}` in the TabQuest checkout that TABQUEST_HOME "
                "points at. If the file is gone, open the Draft fix again to generate it again."
            )
        out += [
            f"- Regression test from TabQuest codegen: `{safe_path}` in the app storage directory. " + shown,
            save,
            "  2. In that checkout run `pnpm exec playwright test tests/generated`. It fails while the "
            "problem is on the page and passes once it is fixed.",
            "  3. To test another copy of the page, for example a local build with your fix, set "
            "`TABQUEST_TASK_URL` to its URL first.",
        ]
    else:
        reason = md_text(regression_problem) if regression_problem else "codegen did not run"
        out.append(f"- No regression test was generated: {reason}.")
    out.append("- Patrol the Target again; the finding should move to `fixed`.")
    out += [
        "",
        "_This draft is based on a bounded keyboard audit (Tab, Shift+Tab, Enter, Space, Escape). "
        "It is not a compliance check and not proof that the page is accessible._",
        "",
    ]
    return "\n".join(out)


