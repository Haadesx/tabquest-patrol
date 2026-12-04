"""v1.1 route tests: regression notifications on ``run`` and the ``draft-fix`` route."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from backend import routes
from backend.tests.route_helpers import SpawnSpy, add_target, dump, needs_node

TRAP = {"kind": "trap", "nodes": ["n#0", "n#1"], "container": "Join the Coven", "replay": ["Shift+Tab", "Enter"],
        "explanation": "focus cycles and no key leaves"}
BLOCKED = {"kind": "blocked", "nodes": [], "container": None, "replay": [], "explanation": "goal never reached"}
LOOP = {"kind": "intentional-loop", "nodes": [], "container": "Settings", "replay": ["Tab"], "explanation": "modal"}
DONE = {"kind": "completed", "nodes": [], "container": None, "replay": ["Tab"], "explanation": "goal"}


class Recorder:
    def __init__(self, fail: bool = False):
        self.notes: list[tuple[str, str, dict]] = []
        self.fail = fail

    def __call__(self, title: str, body: str, meta: dict) -> bool:
        if self.fail:
            return False
        self.notes.append((title, body, meta))
        return True


def _run(monkeypatch, tid, findings, rec, truncated=False, exit_code="1"):
    monkeypatch.setenv("FAKE_FINDINGS", json.dumps(findings))
    monkeypatch.setenv("FAKE_TRUNCATED", "1" if truncated else "0")
    monkeypatch.setenv("FAKE_EXIT", exit_code)
    r = routes.run_targets({"targetId": tid}, rec)
    assert r.status == 200, r.body
    return r.body["results"][0]


# ---- notifications on run ----------------------------------------------------


@needs_node
def test_baseline_is_silent_then_new_trap_alerts_then_rerun_is_silent(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    first = _run(monkeypatch, tid, [TRAP, BLOCKED], rec)
    assert first["notification"] == {"type": "none", "alerts": 0, "delivered": 0}
    assert rec.notes == []

    # a fixed page: nothing new
    _run(monkeypatch, tid, [DONE, LOOP], rec)
    assert rec.notes == []

    # the trap comes back with a new loop beside it: one alert, for the trap only
    res = _run(monkeypatch, tid, [DONE, LOOP, TRAP], rec)
    assert res["notification"] == {"type": "regression", "alerts": 1, "delivered": 1}
    ((title, body, meta),) = rec.notes
    assert title == "New keyboard trap at https://example.com/shop/"
    assert "Container: Join the Coven" in body and "Replay keys: Shift+Tab, Enter" in body
    assert meta["kind"] == "trap" and meta["targetId"] == tid
    rep = routes.report(tid).body["reports"][0]
    assert meta["findingKey"] in {e["key"] for e in rep["diff"]["entries"] if e["status"] == "new"}

    # the same findings again, in another order: idempotent
    res = _run(monkeypatch, tid, [TRAP, LOOP, DONE], rec)
    assert res["notification"]["type"] == "none" and len(rec.notes) == 1


@needs_node
def test_truncated_run_sends_inconclusive_notice_not_a_trap_alert(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    _run(monkeypatch, tid, [DONE], rec)
    res = _run(monkeypatch, tid, [TRAP], rec, truncated=True)
    assert res["status"] == "inconclusive"
    assert res["notification"] == {"type": "inconclusive", "alerts": 0, "delivered": 1}
    ((title, body, meta),) = rec.notes
    assert title.startswith("Inconclusive patrol at") and meta["kind"] == "inconclusive"
    assert "trap" not in title
    # still truncated: no repeat
    _run(monkeypatch, tid, [TRAP], rec, truncated=True)
    assert len(rec.notes) == 1


@needs_node
def test_error_run_diffs_against_previous_usable_run(configured, monkeypatch):
    rec = Recorder()
    tid = add_target()
    _run(monkeypatch, tid, [DONE], rec)
    err = _run(monkeypatch, tid, [TRAP], rec, exit_code="2")
    assert err["status"] == "error" and err["notification"]["type"] == "none"
    res = _run(monkeypatch, tid, [TRAP], rec)
    assert res["notification"]["type"] == "regression" and len(rec.notes) == 1


@needs_node
def test_no_notifier_or_failing_notifier_still_records_the_run(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [DONE], None)
    res = _run(monkeypatch, tid, [TRAP], None)
    assert res["notification"] == {"type": "regression", "alerts": 1, "delivered": 0}
    tid2 = add_target(url="https://example.org/")
    _run(monkeypatch, tid2, [DONE], Recorder(fail=True))
    res = _run(monkeypatch, tid2, [BLOCKED], Recorder(fail=True))
    assert res["notification"] == {"type": "regression", "alerts": 1, "delivered": 0}


def test_gateway_notifier_uses_state_notify_from_request_app():
    calls = []

    class State:
        def notify(self, kind, title, body, *, meta=None):
            calls.append((kind, title, body, meta))

    request = SimpleNamespace(app={"state": State()})
    send = routes.gateway_notifier(request, SimpleNamespace())
    assert send is not None and send("t", "b", {"k": 1}) is True
    assert calls == [("tabquest-patrol", "t", "b", {"k": 1})]

    ctx = SimpleNamespace(http_app={"state": State()})
    assert routes.gateway_notifier(SimpleNamespace(), ctx) is not None
    assert routes.gateway_notifier(SimpleNamespace(app={}), SimpleNamespace()) is None
    assert routes.gateway_notifier(SimpleNamespace(app={"state": object()}), SimpleNamespace()) is None

    class Broken:
        def notify(self, *a, **k):
            raise RuntimeError("bus down")

    assert routes.gateway_notifier(SimpleNamespace(app={"state": Broken()}), None)("t", "b", {}) is False


def test_run_route_is_wired_with_a_notifier(configured, monkeypatch):
    seen = {}

    def fake_run(body, notifier=None):
        seen["notifier"] = notifier
        return routes.ok({"results": []})

    monkeypatch.setattr(routes, "run_targets", fake_run)
    monkeypatch.setattr(routes, "_json_response", lambda resp: resp)  # aiohttp is the gateway's
    (run_route,) = [r for r in routes.build_routes() if r.path == "/run"]

    class State:
        def notify(self, *a, **k):
            pass

    request = SimpleNamespace(app={"state": State()}, can_read_body=False, query={})
    asyncio.run(run_route.handler(request, SimpleNamespace(data_dir=str(configured))))
    assert callable(seen["notifier"])


def test_build_routes_has_draft_fix():
    assert ("POST", "/draft-fix") in {(r.method, r.path) for r in routes.build_routes()}


# ---- draft-fix ---------------------------------------------------------------


def _key(tid, kind):
    rep = routes.report(tid).body["reports"][0]
    return next(e["key"] for e in rep["diff"]["entries"] if e["finding"]["kind"] == kind)


def test_draft_fix_validation(configured, monkeypatch):
    spy = SpawnSpy(monkeypatch)
    assert routes.draft_fix([]).status == 400
    r = routes.draft_fix({"findingKey": "k"})
    assert r.status == 400 and r.body["error"]["field"] == "targetId"
    r = routes.draft_fix({"targetId": "t-x"})
    assert r.status == 400 and r.body["error"]["field"] == "findingKey"
    r = routes.draft_fix({"targetId": "t-x", "findingKey": "k" * 5000})
    assert r.status == 400 and r.body["error"]["field"] == "findingKey"
    assert routes.draft_fix({"targetId": "nope", "findingKey": "k"}).status == 404
    tid = add_target()
    r = routes.draft_fix({"targetId": tid, "findingKey": "k"})
    assert r.status == 409 and r.body["error"]["code"] == "no-run"
    assert spy.calls == 0


@needs_node
def test_draft_fix_for_a_trap_with_regression_test(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP, BLOCKED, LOOP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")  # the fake CLI exits with FAKE_EXIT for codegen too
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.status == 200, r.body
    b = r.body
    assert b["kind"] == "trap" and b["closeControl"] == "unknown"  # the fake trace has no nodes
    test = {k: v for k, v in b["regressionTest"].items() if k != "source"}  # source: Requirement 43.2
    assert test == {"path": f"codegen/{tid}/fake.spec.ts", "fileName": "fake.spec.ts"}
    assert (configured / "codegen" / tid / "fake.spec.ts").is_file()
    md = b["markdown"]
    assert "Join the Coven" in md and "`Shift+Tab` \u2192 `Enter`" in md
    assert 'aria-label="Close"' in md and "dialog.showModal()" in md
    assert f"`codegen/{tid}/fake.spec.ts`" in md
    text = dump(r)
    assert str(configured) not in text and str(configured).replace("\\", "/") not in text

    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "blocked")})
    assert r.status == 200 and r.body["kind"] == "blocked"

    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "intentional-loop")})
    assert r.status == 400 and r.body["error"]["field"] == "findingKey"
    assert routes.draft_fix({"targetId": tid, "findingKey": "missing"}).status == 404


@needs_node
def test_draft_fix_reads_close_control_from_the_trace(configured, monkeypatch, tmp_path):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    run = routes.storage.read_store()["runs"][tid][-1]
    path = configured / run["tracePath"]
    trace = json.loads(path.read_text(encoding="utf-8"))
    trace["nodes"] = {"n#0": {"focus": {"name": "Email", "tag": "input", "inDialog": "Join the Coven"}},
                      "n#1": {"focus": {"name": "Close", "tag": "div", "inDialog": "Join the Coven"}}}
    path.write_text(json.dumps(trace), encoding="utf-8")
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.body["closeControl"] == "non-native"
    assert "not a native `<button>`" in r.body["markdown"]


@needs_node
def test_draft_fix_without_cli_still_returns_a_draft(configured, monkeypatch, tmp_path):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    key = _key(tid, "trap")
    other = tmp_path / "empty-home"
    other.mkdir()
    assert routes.state_write({"tabquestHome": str(other)}).status == 200
    r = routes.draft_fix({"targetId": tid, "findingKey": key})
    assert r.status == 200
    assert r.body["regressionTest"] is None
    assert r.body["regressionTestProblem"]["code"] == "cli-not-built"
    assert "No regression test was generated" in r.body["markdown"]
    assert str(tmp_path) not in dump(r)


@needs_node
def test_draft_fix_refuses_an_inconclusive_run(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None, truncated=True)
    key = routes.report(tid).body["reports"][0]["diff"]["entries"][0]["key"]
    r = routes.draft_fix({"targetId": tid, "findingKey": key})
    assert r.status == 409 and r.body["error"]["code"] == "inconclusive"


@needs_node
def test_report_diff_basis_names_the_later_status(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None, truncated=True)
    basis = routes.report(tid).body["reports"][0]["diffBasis"]
    assert basis["laterStatus"] == "inconclusive" and basis["laterReason"] == "truncated"


@pytest.mark.parametrize("body", [None, "x", 3])
def test_draft_fix_rejects_non_objects(configured, body):
    assert routes.draft_fix(body).status == 400


# v1.11 (issue #36), Requirement 43: the regression test can be run from the draft alone.
@needs_node
def test_draft_fix_returns_the_spec_source_and_the_steps(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP, BLOCKED, LOOP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.status == 200, r.body
    spec = configured / "codegen" / tid / "fake.spec.ts"
    test = r.body["regressionTest"]
    assert test["path"] == f"codegen/{tid}/fake.spec.ts" and test["fileName"] == "fake.spec.ts"
    assert test["source"] == spec.read_text(encoding="utf-8")
    assert "sourceProblem" not in test
    md = r.body["markdown"]
    assert "`tests/generated/fake.spec.ts`" in md and "`pnpm exec playwright test tests/generated`" in md
    text = dump(r)
    assert str(configured) not in text and str(configured).replace("\\", "/") not in text


@needs_node
def test_draft_fix_leaves_out_a_spec_over_64_kib(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    real = routes._generate_spec

    def bigger(store, target_id, trace_rel):
        spec, failed = real(store, target_id, trace_rel)
        spec.write_text("x" * (64 * 1024 + 1), encoding="utf-8")
        return spec, failed

    monkeypatch.setattr(routes, "_generate_spec", bigger)
    test = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")}).body["regressionTest"]
    assert "source" not in test and "too large" in test["sourceProblem"]


@needs_node
def test_draft_fix_spec_of_exactly_64_kib_is_shown(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    real = routes._generate_spec

    def exact(store, target_id, trace_rel):
        spec, failed = real(store, target_id, trace_rel)
        spec.write_text("x" * (64 * 1024), encoding="utf-8")
        return spec, failed

    monkeypatch.setattr(routes, "_generate_spec", exact)
    test = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")}).body["regressionTest"]
    assert len(test["source"]) == 64 * 1024


# Review of #37, Requirement 43.5-43.6: a spec that vanishes or cannot be read keeps the draft,
# and the Verify text says the dialog shows the source only when it does.
SHOWN = "The Draft fix dialog shows its text"


def _with_spec(monkeypatch, change):
    real = routes._generate_spec

    def wrapped(store, target_id, trace_rel):
        spec, failed = real(store, target_id, trace_rel)
        change(spec)
        return spec, failed

    monkeypatch.setattr(routes, "_generate_spec", wrapped)


def _draft_for_trap(monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.status == 200, r.body
    return tid, r.body


def _not_shown(body, tid, why):
    test = body["regressionTest"]
    assert test["path"] == f"codegen/{tid}/fake.spec.ts" and test["fileName"] == "fake.spec.ts"
    assert "source" not in test and why in test["sourceProblem"]
    verify = body["markdown"].split("## Verify", 1)[1]
    assert SHOWN not in verify
    assert "does not show its text" in verify and why in verify
    assert "`tests/generated/fake.spec.ts`" in verify and "`pnpm exec playwright test tests/generated`" in verify
    assert "open the Draft fix again" in verify


@needs_node
def test_draft_fix_keeps_the_draft_when_the_spec_vanishes(configured, monkeypatch):
    _with_spec(monkeypatch, lambda spec: spec.unlink())
    tid, body = _draft_for_trap(monkeypatch)
    _not_shown(body, tid, "could not be read")


@needs_node
def test_draft_fix_keeps_the_draft_when_the_spec_cannot_be_read(configured, monkeypatch):
    def to_directory(spec):
        spec.unlink()
        spec.mkdir()  # stat works, reading the text fails with an OSError

    _with_spec(monkeypatch, to_directory)
    tid, body = _draft_for_trap(monkeypatch)
    _not_shown(body, tid, "could not be read")


@needs_node
def test_draft_fix_spec_that_is_not_utf8_is_not_shown(configured, monkeypatch):
    _with_spec(monkeypatch, lambda spec: spec.write_bytes(b"\xff\xfe\xfa not utf-8"))
    tid, body = _draft_for_trap(monkeypatch)
    _not_shown(body, tid, "not UTF-8")


@needs_node
def test_draft_fix_too_large_spec_says_it_is_not_shown(configured, monkeypatch):
    _with_spec(monkeypatch, lambda spec: spec.write_text("x" * (64 * 1024 + 1), encoding="utf-8"))
    tid, body = _draft_for_trap(monkeypatch)
    _not_shown(body, tid, "too large")


@needs_node
def test_draft_fix_shown_source_says_so(configured, monkeypatch):
    tid, body = _draft_for_trap(monkeypatch)
    assert "source" in body["regressionTest"]
    verify = body["markdown"].split("## Verify", 1)[1]
    assert SHOWN in verify and "does not show its text" not in verify


@needs_node
def test_draft_fix_spec_vanishing_while_listed_keeps_the_draft(configured, monkeypatch):
    real_stat = routes.Path.stat

    def flaky(self, *args, **kwargs):
        if self.name.endswith(".spec.ts"):
            raise FileNotFoundError(2, "gone", str(self))
        return real_stat(self, *args, **kwargs)

    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    monkeypatch.setattr(routes.Path, "stat", flaky)
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    monkeypatch.undo()
    assert r.status == 200, r.body
    assert r.body["regressionTest"] is None
    assert r.body["regressionTestProblem"]["code"] == "codegen-failed"
    assert "could not be read" in r.body["regressionTestProblem"]["message"]
    assert "No regression test was generated" in r.body["markdown"]