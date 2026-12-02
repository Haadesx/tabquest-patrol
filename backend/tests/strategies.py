"""Hypothesis strategies for TabQuest Patrol data."""

from __future__ import annotations

from hypothesis import strategies as st

from backend import patrol_core as pc

keys = st.sampled_from(list(pc.KEYS))
finding_kinds = st.sampled_from(list(pc.FINDING_KINDS))

_text = st.text(max_size=30)
containers = st.one_of(st.none(), _text)

findings = st.fixed_dictionaries(
    {
        "kind": finding_kinds,
        "container": containers,
        "replay": st.lists(keys, max_size=6),
        "explanation": st.text(min_size=1, max_size=40),
    }
)


def _trace(truncated: st.SearchStrategy[bool], fs: st.SearchStrategy[list]) -> st.SearchStrategy[dict]:
    return st.builds(
        lambda t, f, extra: {
            "schema": pc.TRACE_SCHEMA,
            "task": {"id": "x"},
            "recordedAt": "2026-01-01T00:00:00Z",
            "engine": "playwright",
            "findings": f,
            "stats": {"macroStates": 1, "nodes": 1, "presses": 1, "ms": 1, "truncated": t},
            **extra,
        },
        truncated,
        fs,
        st.fixed_dictionaries({}, optional={"browser": _text}),
    )


finding_lists = st.lists(findings, max_size=8)
nonempty_finding_lists = st.lists(findings, min_size=1, max_size=8)
valid_traces = _trace(st.booleans(), finding_lists)
truncated_traces = _trace(st.just(True), finding_lists)
complete_traces = _trace(st.just(False), finding_lists)
complete_traces_with_findings = _trace(st.just(False), nonempty_finding_lists)
complete_traces_no_findings = _trace(st.just(False), st.just([]))

id_strings = st.from_regex(r"[a-z0-9-]{1,12}", fullmatch=True)


def run_from_findings(fs: list[dict], target_id: str = "t-1") -> dict:
    return {
        "runId": "r-1",
        "targetId": target_id,
        "startedAt": "2026-01-01T00:00:00Z",
        "exitCode": 0,
        "verdict": {"status": "trap", "findings": pc.assign_ordinals(fs)},
        "tracePath": None,
    }


run_records = st.builds(run_from_findings, finding_lists)

predicates = st.recursive(
    st.one_of(
        st.builds(lambda t: {"type": "textVisible", "text": t}, _text),
        st.builds(lambda t: {"type": "urlMatches", "pattern": t}, _text),
        st.builds(lambda r, n: {"type": "focused", "role": r, "name": n}, _text, _text),
    ),
    lambda inner: st.builds(
        lambda k, of: {"type": k, "of": of}, st.sampled_from(["all", "any"]), st.lists(inner, max_size=3)
    ),
    max_leaves=6,
)

bounds = st.fixed_dictionaries(
    {
        "maxMacroStates": st.integers(1, 1000),
        "maxTabRing": st.integers(1, 1000),
        "maxDepth": st.integers(1, 1000),
        "timeoutMs": st.integers(1, 10**6),
    }
)

task_files = st.fixed_dictionaries(
    {
        "id": id_strings,
        "title": _text,
        "startUrl": st.sampled_from(["https://example.com/", "http://localhost:3000/a?b=1", "/x/"]),
        "goal": predicates,
        "keys": st.lists(keys, min_size=1, max_size=5, unique=True),
        "bounds": bounds,
    }
)

_verdict_status = st.sampled_from(list(pc.VERDICT_PRECEDENCE) + ["inconclusive"])


@st.composite
def verdicts(draw) -> dict:
    fs = draw(finding_lists)
    return {"status": draw(_verdict_status), "findings": pc.assign_ordinals(fs)}


@st.composite
def run_record_for(draw, target_id: str) -> dict:
    rid = draw(id_strings)
    fs = draw(finding_lists)
    return {
        "runId": rid,
        "targetId": target_id,
        "startedAt": "2026-01-01T00:00:00Z",
        "exitCode": draw(st.sampled_from([0, 1, None])),
        "verdict": draw(
            st.one_of(
                verdicts(),
                st.just({"status": "not-run"}),
                st.just(pc.error_verdict("timeout", "x")),
            )
        ),
        "tracePath": draw(st.one_of(st.none(), st.just("traces/x.json"))),
    }


@st.composite
def stores(draw) -> dict:
    n = draw(st.integers(0, 3))
    ids = [f"t-{i}" for i in range(n)]
    targets = [
        {
            "targetId": tid,
            "url": draw(st.sampled_from(["https://example.com/", "http://localhost:8080/p"])),
            "taskRef": {"kind": draw(st.sampled_from(["generated", "provided"])), "taskPath": "tasks/x.json"},
            "createdAt": "2026-01-01T00:00:00Z",
        }
        for tid in ids
    ]
    runs = {tid: draw(st.lists(run_record_for(tid), max_size=4)) for tid in ids}
    return {
        "schemaVersion": pc.STORE_SCHEMA_VERSION,
        "state": {"tabquestHome": draw(st.one_of(st.none(), _text))},
        "targets": targets,
        "runs": runs,
    }


json_scalars = st.one_of(
    st.none(), st.booleans(), st.integers(), st.floats(allow_nan=False), st.text(max_size=10)
)
json_values = st.recursive(
    json_scalars,
    lambda inner: st.one_of(
        st.lists(inner, max_size=4),
        st.dictionaries(st.text(max_size=8), inner, max_size=4),
    ),
    max_leaves=12,
)

# Malformed-ish values that look like the real thing.
_near_keys = st.sampled_from(["schema", "findings", "stats", "kind", "replay", "schemaVersion", "targets"])
near_miss_values = st.dictionaries(_near_keys, json_values, max_size=5)
arbitrary_values = st.one_of(json_values, near_miss_values)


# ---- v1.1: runs for notification planning ---------------------------------


def usable_run_from_findings(fs: list[dict], truncated: bool, run_id: str = "r-1", target_id: str = "t-1") -> dict:
    """A Run as ``summarise`` would record it, from raw Findings."""
    trace = {"schema": pc.TRACE_SCHEMA, "findings": fs, "stats": {"truncated": truncated}}
    verdict = pc.summarise(trace).value
    return {
        "runId": run_id,
        "targetId": target_id,
        "startedAt": "2026-01-01T00:00:00Z",
        "exitCode": 1,
        "verdict": verdict,
        "tracePath": None,
    }


usable_runs = st.builds(usable_run_from_findings, finding_lists, st.booleans())
complete_runs = st.builds(usable_run_from_findings, finding_lists, st.just(False))
truncated_runs = st.builds(usable_run_from_findings, finding_lists, st.just(True))
_unusable_runs = st.builds(
    lambda v: {"runId": "r-x", "targetId": "t-1", "startedAt": "2026-01-01T00:00:00Z",
               "exitCode": 2, "verdict": v, "tracePath": None},
    st.sampled_from([pc.error_verdict("exit-code", "boom", 2), pc.not_run_verdict()]),
)
notify_runs = st.one_of(usable_runs, _unusable_runs)
