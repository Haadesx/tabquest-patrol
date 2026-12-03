"""v1.2 route tests: CLI exit 3 (Requirement 19) and taskLabel (Requirement 20), with the fake CLI."""

from __future__ import annotations

import json

from backend import routes, storage
from backend.tests.route_helpers import add_target, needs_node

DONE = {"kind": "completed", "nodes": [], "container": None, "replay": ["Tab"], "explanation": "goal"}
LOOP = {"kind": "intentional-loop", "nodes": [], "container": "Settings", "replay": ["Tab"], "explanation": "modal"}


class Recorder:
    def __init__(self):
        self.notes: list[tuple[str, str, dict]] = []

    def __call__(self, title: str, body: str, meta: dict) -> bool:
        self.notes.append((title, body, meta))
        return True


def _run(monkeypatch, tid, findings, rec, truncated, exit_code, no_trace=False):
    monkeypatch.setenv("FAKE_FINDINGS", json.dumps(findings))
    monkeypatch.setenv("FAKE_TRUNCATED", "1" if truncated else "0")
    monkeypatch.setenv("FAKE_EXIT", str(exit_code))
    if no_trace:
        monkeypatch.setenv("FAKE_NO_TRACE", "1")
    else:
        monkeypatch.delenv("FAKE_NO_TRACE", raising=False)
    r = routes.run_targets({"targetId": tid}, rec)
    assert r.status == 200, r.body
    return r.body["results"][0]


@needs_node
def test_exit_3_truncated_is_inconclusive_and_sends_the_notice(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    first = _run(monkeypatch, tid, [DONE], rec, truncated=False, exit_code=0)
    assert first["status"] == "completed"
    res = _run(monkeypatch, tid, [LOOP], rec, truncated=True, exit_code=3)
    assert res["status"] == "inconclusive", res
    assert res["exitCode"] == 3 and "message" not in res
    assert res["notification"] == {"type": "inconclusive", "alerts": 0, "delivered": 1}
    ((title, _body, meta),) = rec.notes
    assert title.startswith("Inconclusive patrol at") and meta["kind"] == "inconclusive"
    rep = routes.report(tid).body["reports"][0]
    assert rep["verdict"]["status"] == "inconclusive" and rep["verdict"]["reason"] == "truncated"


@needs_node
def test_exit_3_as_first_run_is_inconclusive_not_error(configured, monkeypatch):
    tid = add_target()
    res = _run(monkeypatch, tid, [], Recorder(), truncated=True, exit_code=3)
    assert res["status"] == "inconclusive"


@needs_node
def test_exit_3_without_a_trace_is_trace_missing(configured, monkeypatch):
    tid = add_target()
    res = _run(monkeypatch, tid, [], Recorder(), truncated=True, exit_code=3, no_trace=True)
    assert res["status"] == "error" and res["reason"] == "trace-missing"


@needs_node
def test_other_exit_codes_stay_errors(configured, monkeypatch):
    tid = add_target()
    for code in (2, 4, 137):
        res = _run(monkeypatch, tid, [DONE], Recorder(), truncated=False, exit_code=code)
        assert res["status"] == "error" and res["reason"] == "exit-code" and res["exitCode"] == code


def test_task_labels_in_targets_and_report(data_dir, tmp_path):
    task = tmp_path / "cursed-checkout.task.json"
    task.write_text(json.dumps({
        "id": "cursed-checkout", "title": "t", "startUrl": "/", "goal": {"type": "textVisible", "text": "x"},
        "keys": ["Tab"], "bounds": {"maxMacroStates": 1, "maxTabRing": 1, "maxDepth": 1, "timeoutMs": 1},
    }), encoding="utf-8")
    url = "https://example.com/fixtures/"
    provided = routes.targets_add({"url": url, "taskPath": str(task)})
    assert provided.status == 201, provided.body
    generated = add_target(goal="Order\nplaced", url=url)

    by_id = {t["targetId"]: t for t in routes.targets_list().body["targets"]}
    assert by_id[provided.body["targetId"]]["taskLabel"] == "cursed-checkout"
    assert by_id[generated]["taskLabel"] == "Order placed"
    reports = {r["targetId"]: r for r in routes.report().body["reports"]}
    assert reports[provided.body["targetId"]]["taskLabel"] == "cursed-checkout"
    assert reports[generated]["taskLabel"] == "Order placed"


def test_pre_v12_generated_target_without_goal_text_gets_fallback_label(data_dir):
    tid = add_target()
    def drop_goal_text(store):
        for t in store["targets"]:
            t.pop("goalText", None)

    storage.mutate_store(drop_goal_text)
    assert "goalText" not in storage.read_store()["targets"][0]
    (entry,) = routes.targets_list().body["targets"]
    assert entry["targetId"] == tid and entry["taskLabel"] == "goal task"
    assert routes.report(tid).body["reports"][0]["taskLabel"] == "goal task"


@needs_node
def test_truncated_run_reports_unseen_not_fixed(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [DONE, LOOP], Recorder(), truncated=False, exit_code=0)
    _run(monkeypatch, tid, [DONE], Recorder(), truncated=True, exit_code=3)
    rep = routes.report(tid).body["reports"][0]
    assert rep["counts"] == {"new": 0, "fixed": 0, "unchanged": 1, "unseen": 1}
    statuses = {e["finding"]["kind"]: e["status"] for e in rep["diff"]["entries"]}
    assert statuses == {"completed": "unchanged", "intentional-loop": "unseen"}
    # a complete rerun diffs against the truncated run: nothing is unseen any more
    _run(monkeypatch, tid, [DONE], Recorder(), truncated=False, exit_code=0)
    rep = routes.report(tid).body["reports"][0]
    assert rep["counts"]["unseen"] == 0