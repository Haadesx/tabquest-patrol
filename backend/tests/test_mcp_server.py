"""The Patrol MCP server as a real process, and the locks it shares with the gateway (v1.3)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from backend import mcp_server, routes, storage
from backend.tests.route_helpers import add_target, needs_node

ROOT = Path(__file__).resolve().parents[2]
LAUNCH = ROOT / "backend" / "mcp_launch.py"


def _env(data_dir: Path, **extra: str) -> dict:
    env = dict(os.environ)
    env[mcp_server.ENV_DATA_DIR] = str(data_dir)
    env.pop("PYTHONPATH", None)
    env.update(extra)
    return env


def _stdio(data_dir: Path, messages: list, **extra: str) -> list[dict]:
    text = "".join((m if isinstance(m, str) else json.dumps(m)) + "\n" for m in messages)
    proc = subprocess.run(
        [sys.executable, str(LAUNCH)], input=text.encode("utf-8"), capture_output=True,
        env=_env(data_dir, **extra), cwd=str(ROOT.parent), timeout=120,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    return [json.loads(line) for line in proc.stdout.decode("utf-8").splitlines()]


def _payload(reply: dict) -> dict:
    return json.loads(reply["result"]["content"][0]["text"])


def test_launcher_speaks_mcp_over_stdio(tmp_path):
    """Run from another directory, as kiro-cli does: the launcher finds its own package."""
    replies = _stdio(tmp_path / "data", [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        "{not json",
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "patrol_state", "arguments": {}}},
        {"jsonrpc": "2.0", "id": "u", "method": "resources/list"},
    ])
    assert [r["id"] for r in replies] == [1, 2, None, 3, "u"]
    assert replies[0]["result"]["serverInfo"]["name"] == "patrol"
    names = [t["name"] for t in replies[1]["result"]["tools"]]
    assert names == ["patrol_state", "patrol_targets", "patrol_add_target", "patrol_run", "patrol_report", "patrol_draft_fix"]
    assert replies[2]["error"]["code"] == -32700
    state = _payload(replies[3])
    assert state["status"] == 200 and state["targetCount"] == 0
    assert replies[4]["error"]["code"] == -32601
    assert (tmp_path / "data" / "locks").is_dir()


def test_default_data_dir_is_the_gateway_data_dir(monkeypatch):
    """Requirement 23.8: <app dir>/data, the ctx.data_dir Crew gives the routes."""
    monkeypatch.delenv(mcp_server.ENV_DATA_DIR, raising=False)
    assert mcp_server.default_data_dir() == ROOT / "data"


def test_add_then_list_through_tools(data_dir):
    add = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "patrol_add_target", "arguments": {"url": "https://example.com/", "goalText": "Order placed"}}})
    body = _payload(add)
    assert body["status"] == 201 and add["result"]["isError"] is False
    listed = _payload(mcp_server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                                 "params": {"name": "patrol_targets"}}))
    assert [t["targetId"] for t in listed["targets"]] == [body["targetId"]]
    assert listed["targets"][0]["taskLabel"] == "Order placed"


def test_route_error_is_a_tool_error(data_dir):
    reply = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                       "params": {"name": "patrol_run", "arguments": {"targetId": "t-nope"}}})
    assert reply["result"]["isError"] is True
    assert _payload(reply)["error"]["code"] == "not-found"


def test_a_raising_handler_is_one_error_and_not_the_end(data_dir, monkeypatch):
    def boom(_a):
        raise RuntimeError("secret detail")

    monkeypatch.setitem(mcp_server.HANDLERS, "patrol_state", boom)
    reply = mcp_server.handle_message({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "patrol_state"}})
    assert reply["error"]["code"] == -32603 and "secret detail" not in reply["error"]["message"]


@needs_node
def test_patrol_run_queues_notifications_for_the_relay(configured, monkeypatch):
    """Requirement 24.1-24.2 with the fake CLI: baseline, then a new trap, then an unchanged rerun."""
    tid = add_target()
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "patrol_run", "arguments": {"targetId": tid}}}
    monkeypatch.setenv("FAKE_EXIT", "0")
    monkeypatch.setenv("FAKE_FINDINGS", "[]")
    first = _payload(mcp_server.handle_message(call))
    assert first["queued"] == 0 and storage.outbox_entries() == []
    monkeypatch.setenv("FAKE_EXIT", "1")
    monkeypatch.delenv("FAKE_FINDINGS")
    second = _payload(mcp_server.handle_message(call))
    (result,) = second["results"]
    assert result["notification"] == {"type": "regression", "alerts": 1, "delivered": 0}
    assert second["queued"] == 1
    ((_rel, note),) = storage.outbox_entries()
    assert "trap" in note["title"] and "example.com" in note["title"]
    assert "Tab" in note["body"] and note["meta"]["targetId"] == tid
    third = _payload(mcp_server.handle_message(call))
    assert third["queued"] == 0
    # the Relay hands the queued message to state.notify exactly as the run route does
    calls = []

    class State:
        def notify(self, source, title, body, meta=None):
            calls.append((source, title, body, meta))

    notifier = routes.gateway_notifier(None, type("Ctx", (), {"http_app": {"state": State()}})())
    assert routes.drain_outbox(notifier) == 1
    assert calls == [("tabquest-patrol", note["title"], note["body"], note["meta"])]
    assert storage.outbox_entries() == []


def test_relay_task_starts_on_startup_and_stops_on_shutdown(tmp_path, monkeypatch):
    """Requirements 24.2 and 24.4: on_startup starts the Relay with the gateway state's notify."""
    import asyncio

    from backend import app_hooks

    calls = []

    class State:
        def notify(self, source, title, body, meta=None):
            calls.append(title)

    class Ctx:
        data_dir = tmp_path / "data"
        http_app = {"state": State()}

    monkeypatch.setattr(app_hooks, "RELAY_INTERVAL_S", 0.05)

    async def scenario():
        await app_hooks.on_startup(Ctx())
        try:
            assert app_hooks._relay_task is not None and not app_hooks._relay_task.done()
            storage.queue_notification({"title": "queued while running", "body": "b", "meta": {}})
            for _ in range(100):
                if calls:
                    break
                await asyncio.sleep(0.05)
        finally:
            await app_hooks.on_shutdown(Ctx())
        assert app_hooks._relay_task is None

    try:
        asyncio.run(scenario())
    finally:
        storage.unbind()
        routes.reset_busy()
    assert calls == ["queued while running"]


def test_no_gateway_notify_keeps_the_outbox(data_dir):
    """Requirement 24.3: without notify, nothing is dropped."""
    storage.queue_notification({"title": "t", "body": "b", "meta": {}})
    assert routes.drain_outbox(None) == 0
    assert routes.drain_outbox(lambda *a: False) == 0
    assert len(storage.outbox_entries()) == 1


# ---------------------------------------------------------------------------
# Locks across processes (Requirement 25)
# ---------------------------------------------------------------------------

_HOLDER = textwrap.dedent(
    """
    import sys, time
    sys.path.insert(0, sys.argv[1])
    from backend import storage
    storage.bind(sys.argv[2])
    lock = storage.run_lock(sys.argv[3]) if sys.argv[3] != "store" else storage.ProcessLock(
        storage.storage_dir() / storage.LOCKS_DIR / storage.STORE_LOCK_FILE)
    assert lock.acquire(5)
    print("held", flush=True)
    time.sleep(60)
    """
)


def _hold(data_dir: Path, what: str) -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(ROOT), str(data_dir), what],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    assert proc.stdout is not None
    assert proc.stdout.readline().strip() == "held", proc.stderr.read() if proc.stderr else ""
    return proc


def _stop(proc: subprocess.Popen) -> None:
    proc.kill()
    proc.wait(timeout=10)


@needs_node
def test_a_run_held_by_another_process_is_busy(configured):
    tid = add_target()
    holder = _hold(configured, tid)
    try:
        r = routes.run_targets({"targetId": tid})
        assert r.status == 409 and r.body["error"]["code"] == "busy"
        r = routes.targets_remove(tid)
        assert r.status == 409
        all_run = routes.run_targets({})
        assert all_run.body["results"] == [{"targetId": tid, "status": "busy"}]
    finally:
        _stop(holder)
    # Requirement 25.3: the killed holder left no stale lock
    r = routes.run_targets({"targetId": tid})
    assert r.status == 200, r.body


def test_store_waits_for_another_process_then_fails_readably(data_dir, monkeypatch):
    holder = _hold(data_dir, "store")
    try:
        monkeypatch.setattr(storage, "STORE_LOCK_TIMEOUT_S", 0.3)
        r = routes.targets_list()
        assert r.status == 500
        assert "locked by another process" in r.body["error"]["message"]
    finally:
        _stop(holder)
    assert routes.targets_list().status == 200


_WRITER = textwrap.dedent(
    """
    import sys
    sys.path.insert(0, sys.argv[1])
    from backend import routes, storage
    storage.bind(sys.argv[2])
    for i in range(int(sys.argv[4])):
        r = routes.targets_add({"url": f"https://example.com/{sys.argv[3]}/{i}", "goalText": "Order placed"})
        assert r.status == 201, r.body
    """
)


def test_concurrent_writers_in_two_processes_lose_nothing(tmp_path):
    data = tmp_path / "data"
    storage.bind(data)
    try:
        n = 15
        procs = [
            subprocess.Popen([sys.executable, "-c", _WRITER, str(ROOT), str(data), name, str(n)],
                             stderr=subprocess.PIPE, text=True)
            for name in ("a", "b")
        ]
        for p in procs:
            _out, err = p.communicate(timeout=120)
            assert p.returncode == 0, err
        urls = {t["url"] for t in storage.read_store()["targets"]}
        assert urls == {f"https://example.com/{w}/{i}" for w in ("a", "b") for i in range(n)}
    finally:
        storage.unbind()


def test_one_thread_reenters_the_store_lock(data_dir):
    """A read inside a mutation does not deadlock on its own file lock."""
    seen = storage.mutate_store(lambda s: storage.read_store()["schemaVersion"])
    assert seen == storage.read_store()["schemaVersion"]


def test_add_target_goal_text_description_names_the_page_of_the_flow():
    # spec Requirement 42.4 (issue #34)
    tool = next(t for t in mcp_server.TOOLS if t["name"] == "patrol_add_target")
    text = tool["inputSchema"]["properties"]["goalText"]["description"]
    assert "page where this flow happens" in text and "not a site index" in text and "inconclusive" in text
