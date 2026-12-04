"""v1.12 (issue #42): run history in GET report and patrol_report (Requirement 44)."""

from __future__ import annotations

from backend import mcp_server, routes
from backend.tests.route_helpers import add_target, needs_node
from backend.tests.test_routes_v11 import BLOCKED, DONE, LOOP, TRAP, Recorder, _run


def _history(tid):
    r = routes.report(tid)
    assert r.status == 200, r.body
    return r.body["reports"][0]["history"]


def test_a_target_that_never_ran_has_an_empty_history(configured):
    tid = add_target()
    assert _history(tid) == []


@needs_node
def test_history_lists_runs_newest_first_with_their_change(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    _run(monkeypatch, tid, [TRAP, BLOCKED], rec)  # baseline: trap + blocked
    _run(monkeypatch, tid, [DONE, LOOP], rec, exit_code="0")  # fixed page
    _run(monkeypatch, tid, [DONE, LOOP, TRAP], rec)  # the trap comes back
    history = _history(tid)
    assert [h["status"] for h in history] == ["trap", "completed", "trap"]
    assert [h["exitCode"] for h in history] == [1, 0, 1]
    assert [h["findingCount"] for h in history] == [3, 2, 2]
    newest, middle, first = history
    assert first["change"] == {"baseline": True, "new": 2, "fixed": 0, "unchanged": 0, "unseen": 0}
    assert middle["change"] == {"baseline": False, "new": 2, "fixed": 2, "unchanged": 0, "unseen": 0}
    assert newest["change"] == {"baseline": False, "new": 1, "fixed": 0, "unchanged": 2, "unseen": 0}
    report = routes.report(tid).body["reports"][0]
    assert report["counts"] == {k: newest["change"][k] for k in ("new", "fixed", "unchanged", "unseen")}
    assert history[0]["runId"] == report["runId"]


@needs_node
def test_an_error_run_has_no_change_and_does_not_break_the_chain(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], rec)
    _run(monkeypatch, tid, [TRAP], rec, exit_code="2")  # the CLI fails: an error run
    _run(monkeypatch, tid, [TRAP], rec)
    newest, failed, first = _history(tid)
    assert failed["status"] == "error" and failed["change"] is None
    assert first["change"]["baseline"] is True
    # compared with the first run, not with the error run
    assert newest["change"] == {"baseline": False, "new": 0, "fixed": 0, "unchanged": 1, "unseen": 0}


@needs_node
def test_patrol_report_tool_returns_the_history(configured, monkeypatch):
    import json

    tid = add_target()
    _run(monkeypatch, tid, [TRAP], Recorder())
    reply = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                       "params": {"name": "patrol_report", "arguments": {"targetId": tid}}})
    body = json.loads(reply["result"]["content"][0]["text"])
    history = body["reports"][0]["history"]
    assert len(history) == 1 and history == routes.report(tid).body["reports"][0]["history"]
