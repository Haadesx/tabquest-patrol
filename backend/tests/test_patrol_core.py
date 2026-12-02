"""Golden examples for patrol_core."""
from backend import patrol_core as pc


def trace(findings, truncated=False):
    return {
        "schema": "tabquest.trace/v1",
        "task": {"id": "cursed-checkout", "title": "t", "startUrl": "/", "goal": {"type": "textVisible", "text": "x"},
                 "keys": ["Tab"], "bounds": pc.DEFAULT_BOUNDS},
        "recordedAt": "2026-12-02T05:00:00.000Z",
        "engine": "playwright",
        "browser": "chromium",
        "nodes": {}, "macros": {}, "edges": [], "steps": [],
        "findings": findings,
        "stats": {"macroStates": 3, "nodes": 4, "presses": 9, "ms": 12.5, "truncated": truncated},
    }


def finding(kind, container=None, replay=("Tab",)):
    return {"kind": kind, "nodes": ["a#1"], "container": container, "replay": list(replay), "explanation": "because"}


def test_one_verdict_per_status():
    for kind in pc.VERDICT_PRECEDENCE:
        assert pc.summarise(trace([finding(kind)])).value["status"] == kind
    assert pc.summarise(trace([])).value["status"] == "inconclusive"
    assert pc.summarise(trace([finding("trap")], truncated=True)).value["status"] == "inconclusive"
    assert pc.error_verdict("timeout", "m")["status"] == "error"
    assert pc.not_run_verdict()["status"] == "not-run"


def test_precedence_trap_over_others():
    r = pc.summarise(trace([finding("completed"), finding("focus-lost"), finding("trap")]))
    assert r.value["status"] == "trap"


def test_completed_outranks_intentional_loop():
    r = pc.summarise(trace([finding("intentional-loop", "dialog#m"), finding("completed")]))
    assert r.value["status"] == "completed"
    assert [f["kind"] for f in r.value["findings"]] == ["intentional-loop", "completed"]
    assert pc.summarise(trace([finding("intentional-loop", "dialog#m")])).value["status"] == "intentional-loop"
    assert pc.summarise(trace([finding("intentional-loop"), finding("completed")], truncated=True)).value["status"] == "inconclusive"
    assert pc.VERDICT_PRECEDENCE == ("trap", "blocked", "focus-lost", "completed", "intentional-loop")


def test_real_shaped_trace_extra_fields_accepted():
    assert pc.validate_trace(trace([finding("intentional-loop", "dialog#m")])).ok


def test_goal_text_lengths():
    assert not pc.generate_task_file("a", "https://e.com/", "").ok
    assert pc.generate_task_file("a", "https://e.com/", "x" * 500).ok
    r = pc.generate_task_file("a", "https://e.com/", "x" * 501)
    assert not r.ok and r.field == "goalText"


def test_single_run_diff_has_no_fixed():
    run = {"targetId": "t-1", "verdict": {"status": "trap", "findings": pc.assign_ordinals([
        {"kind": "trap", "container": None, "replay": ["Tab"], "explanation": "e"}])}}
    d = pc.diff_runs(None, run)
    assert d["baseline"] and [e["status"] for e in d["entries"]] == ["new"]


def test_fixed_and_unchanged():
    a = {"verdict": {"findings": [{"kind": "trap", "container": "c", "replay": ["Tab"], "explanation": "e", "ordinal": 0},
                                  {"kind": "blocked", "container": None, "replay": [], "explanation": "e", "ordinal": 0}]}}
    b = {"targetId": "t", "verdict": {"findings": [{"kind": "trap", "container": "c", "replay": ["Tab"], "explanation": "e", "ordinal": 0}]}}
    d = pc.diff_runs(a, b)
    assert sorted(e["status"] for e in d["entries"]) == ["fixed", "unchanged"]
    assert not d["baseline"]


def test_newer_store_version_rejected_naming_version():
    s = pc.empty_store()
    s["schemaVersion"] = pc.STORE_SCHEMA_VERSION + 6
    r = pc.validate_store(s)
    assert not r.ok and str(pc.STORE_SCHEMA_VERSION + 6) in r.message


def test_null_and_empty_container_are_distinct():
    assert pc.finding_key("trap", None, [], 0) != pc.finding_key("trap", "", [], 0)


def test_urls():
    assert pc.is_http_url("https://example.com/a")
    assert not pc.is_http_url("javascript:alert(1)")
    assert not pc.is_http_url("file:///etc/passwd")
    assert not pc.is_http_url("https://")
