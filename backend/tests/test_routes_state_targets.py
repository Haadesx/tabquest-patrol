import json

import pytest

from backend import app_hooks, cli_runner, routes, storage
from backend.tests.route_helpers import add_target, dump


def _store_bytes(data_dir):
    p = data_dir / "store.json"
    return p.read_bytes() if p.exists() else b""


# ---- targets: add ----------------------------------------------------------


def test_add_with_goal_text_writes_generated_task(data_dir):
    tid = add_target("Order placed")
    r = routes.targets_list()
    assert r.body["targets"][0]["targetId"] == tid
    assert r.body["targets"][0]["status"] == "not-run"
    task = json.loads((data_dir / "tasks" / f"{tid}.json").read_text())
    assert task["goal"] == {"type": "textVisible", "text": "Order placed"}


@pytest.mark.parametrize(
    "body, field",
    [
        ({"url": "https://e.com/"}, "taskPath"),
        ({"url": "https://e.com/", "taskPath": "x", "goalText": "y"}, "taskPath"),
        ({"url": "ftp://e.com/", "goalText": "y"}, "url"),
        ({"url": "javascript:alert(1)", "goalText": "y"}, "url"),
        ({"goalText": "y"}, "url"),
        ({"url": "https://e.com/", "goalText": ""}, "goalText"),
        ({"url": "https://e.com/", "goalText": "x" * 501}, "goalText"),
        ({"url": "https://e.com/", "taskPath": "/does/not/exist.json"}, "taskPath"),
    ],
)
def test_add_rejections_leave_store_unchanged(data_dir, body, field):
    before = _store_bytes(data_dir)
    r = routes.targets_add(body)
    assert r.status == 400
    assert r.body["error"]["field"].startswith(field)
    assert _store_bytes(data_dir) == before
    assert not list((data_dir / "tasks").iterdir())


@pytest.mark.parametrize("n", [1, 500])
def test_goal_text_boundaries_accepted(data_dir, n):
    assert routes.targets_add({"url": "https://e.com/", "goalText": "x" * n}).status == 201


def test_add_with_task_path(data_dir, tmp_path):
    task = {
        "id": "mine", "title": "t", "startUrl": "/x/", "goal": {"type": "textVisible", "text": "ok"},
        "keys": ["Tab"], "bounds": {"maxMacroStates": 1, "maxTabRing": 1, "maxDepth": 1, "timeoutMs": 1},
    }
    p = tmp_path / "mine.task.json"
    p.write_text(json.dumps(task))
    r = routes.targets_add({"url": "https://e.com/", "taskPath": str(p)})
    assert r.status == 201
    listed = routes.targets_list()
    assert listed.body["targets"][0]["task"] == {"kind": "provided", "name": "mine.task.json"}
    assert str(tmp_path) not in dump(listed)


def test_add_task_path_invalid_json_and_missing_field(data_dir, tmp_path):
    before = _store_bytes(data_dir)
    bad = tmp_path / "bad.json"
    bad.write_text("{nope")
    assert routes.targets_add({"url": "https://e.com/", "taskPath": str(bad)}).status == 400
    missing = tmp_path / "missing.json"
    missing.write_text(json.dumps({"id": "a", "title": "t"}))
    r = routes.targets_add({"url": "https://e.com/", "taskPath": str(missing)})
    assert r.status == 400 and "startUrl" in r.body["error"]["field"]
    assert routes.targets_add({"url": "https://e.com/", "taskPath": str(tmp_path)}).status == 400
    assert _store_bytes(data_dir) == before


# ---- targets: remove -------------------------------------------------------


def test_remove_deletes_target_runs_and_files(data_dir):
    tid = add_target()
    rel = "traces/r-x.json"
    (data_dir / rel).write_text("{}")

    def seed(s):
        s["runs"][tid].append({
            "runId": "r-x", "targetId": tid, "startedAt": "2026-01-01T00:00:00Z", "exitCode": 0,
            "verdict": {"status": "inconclusive", "reason": "no-findings", "findings": []}, "tracePath": rel,
        })

    storage.mutate_store(seed)
    assert routes.targets_remove(tid).status == 200
    assert storage.read_store()["targets"] == []
    assert storage.read_store()["runs"] == {}
    assert not (data_dir / rel).exists()
    assert not (data_dir / "tasks" / f"{tid}.json").exists()


def test_remove_unknown_is_not_found_and_store_unchanged(data_dir):
    add_target()
    before = _store_bytes(data_dir)
    assert routes.targets_remove("nope").status == 404
    assert _store_bytes(data_dir) == before


# ---- state -----------------------------------------------------------------


def test_state_unset(data_dir, monkeypatch):
    monkeypatch.delenv("TABQUEST_HOME", raising=False)
    r = routes.state_read()
    assert r.body["tabquestHomeSource"] == "unset"
    assert r.body["cliFound"] is False
    assert r.body["targetCount"] == 0
    assert r.body["cliProblem"]["code"] == cli_runner.CliError.TABQUEST_HOME_UNSET


def test_state_environment_source(data_dir, home, monkeypatch):
    monkeypatch.setenv("TABQUEST_HOME", str(home))
    r = routes.state_read()
    assert r.body["tabquestHomeSource"] == "environment"
    assert "tabquestHome" not in r.body
    assert str(home) not in dump(r)


def test_state_write_precedes_environment(data_dir, home, tmp_path, monkeypatch):
    monkeypatch.setenv("TABQUEST_HOME", str(tmp_path))
    r = routes.state_write({"tabquestHome": str(home)})
    assert r.status == 200
    assert r.body["tabquestHomeSource"] == "state"
    assert r.body["tabquestHome"] == str(home)  # the user-supplied value is allowed
    assert r.body["cliFound"] is not None


def test_state_write_invalid_path_unchanged(data_dir, tmp_path, monkeypatch):
    monkeypatch.delenv("TABQUEST_HOME", raising=False)
    before = _store_bytes(data_dir)
    r = routes.state_write({"tabquestHome": str(tmp_path / "missing")})
    assert r.status == 400
    assert _store_bytes(data_dir) == before
    assert routes.state_write({}).status == 400
    assert routes.state_write({"tabquestHome": 5}).status == 400


def test_state_write_null_clears(data_dir, home, monkeypatch):
    monkeypatch.delenv("TABQUEST_HOME", raising=False)
    routes.state_write({"tabquestHome": str(home)})
    r = routes.state_write({"tabquestHome": None})
    assert r.body["tabquestHomeSource"] == "unset"


# ---- hooks and registration ------------------------------------------------


def test_register_routes_returns_the_six_routes():
    recs = app_hooks.register_routes(object())
    assert {r.path for r in recs} == {"/targets", "/run", "/report", "/codegen", "/draft-fix", "/state"}
    assert all(callable(r.handler) and isinstance(r.method, str) for r in recs)


def test_on_startup_creates_storage_dir(tmp_path):
    import asyncio

    class Ctx:
        data_dir = str(tmp_path / "fresh" / "dir")

    asyncio.run(app_hooks.on_startup(Ctx()))
    assert (tmp_path / "fresh" / "dir").is_dir()
    storage.unbind()


def test_on_shutdown_terminates_inflight(monkeypatch):
    import asyncio

    killed = {}

    class P:
        pid = 1

        def poll(self):
            return None

        def terminate(self):
            killed["t"] = True

        def kill(self):
            killed["k"] = True

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(cli_runner, "_kill", lambda p: killed.setdefault("killed", p))
    p = P()
    cli_runner._inflight.add(p)
    try:
        asyncio.run(app_hooks.on_shutdown(object()))
    finally:
        cli_runner._inflight.discard(p)
    assert killed["killed"] is p


def test_adapter_parses_request_and_runs_handler(data_dir, monkeypatch):
    import asyncio

    captured = {}
    monkeypatch.setattr(routes, "_json_response", lambda resp: captured.setdefault("resp", resp))

    class Req:
        query = {}
        can_read_body = True

        async def text(self):
            return json.dumps({"url": "https://e.com/", "goalText": "go"})

    handler = next(r for r in routes.build_routes() if (r.method, r.path) == ("POST", "/targets")).handler
    from types import SimpleNamespace

    asyncio.run(handler(Req(), SimpleNamespace(data_dir=str(data_dir))))
    assert captured["resp"].status == 201


