"""v1.13 (issue #46): the Draft fix gives the Finding as issue text (Requirement 45)."""

from __future__ import annotations

import json

from backend import mcp_server, patrol_core as pc, routes
from backend.tests.route_helpers import add_target, needs_node
from backend.tests.test_routes_v11 import BLOCKED, LOOP, TRAP, _key, _run


def test_build_issue_for_the_cursed_checkout_trap():
    finding = {**TRAP, "replay": ["Tab", "Tab", "Tab", "Enter", "Tab", "Tab"]}
    issue = pc.build_issue(
        target_url="https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/",
        finding=finding,
        started_at="2026-12-03T09:59:10Z",
        regression_file_name="cursed-checkout.spec.ts",
    )
    assert issue["title"] == (
        "Keyboard trap in \u201cJoin the Coven\u201d on https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/"
    )
    body = issue["body"]
    assert "1. Open https://haadesx.github.io/Kiroween26/fixtures/cursed\\-checkout/." not in body  # '-' is not escaped
    assert "1. Open <https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/>." in body  # an autolink (Req 45.7)
    assert "2. Press `Tab` 3 times.\n3. Press `Enter`.\n4. Press `Tab` 2 times." in body
    assert "WCAG 2.1.2 No Keyboard Trap" in body
    assert "What the audit saw (quoted from the page as data): focus cycles and no key leaves" in body
    assert "TabQuest generated `cursed-checkout.spec.ts`" in body
    assert "2026-12-03T09:59:10Z" in body
    assert body.index("## Steps to reproduce") < body.index("## Expected") < body.index("## Actual")
    assert body.index("## Actual") < body.index("## Regression test")
    assert body.rstrip().endswith("It is not a compliance check._")


def test_build_issue_for_a_blocked_goal_without_container_keys_or_test():
    issue = pc.build_issue(target_url="https://x.test/", finding=BLOCKED, started_at="t", regression_file_name=None)
    assert issue["title"] == "Blocked goal on https://x.test/"
    body = issue["body"]
    assert "2. No replay keys were recorded" in body and "Shift+Tab" in body
    assert "WCAG 2.1.1 Keyboard" in body and "2.1.2" not in body
    assert "No regression test was generated" in body


def test_build_issue_clips_a_long_title():
    long = {**TRAP, "container": "x" * 300}
    title = pc.build_issue(target_url="https://x.test/" + "p" * 300, finding=long, started_at="t", regression_file_name=None)["title"]
    assert len(title) == 120 and title.endswith("\u2026") and title.startswith("Keyboard trap in \u201cx")


@needs_node
def test_draft_fix_response_has_the_issue(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP, BLOCKED, LOOP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.status == 200, r.body
    issue = r.body["issue"]
    assert set(issue) == {"title", "body"}
    assert issue["title"] == "Keyboard trap in \u201cJoin the Coven\u201d on https://example.com/shop/"
    assert "2. Press `Shift+Tab`.\n3. Press `Enter`." in issue["body"]
    assert "TabQuest generated `fake.spec.ts`" in issue["body"]
    store = json.loads((configured / "store.json").read_text(encoding="utf-8"))
    started = store["runs"][tid][-1]["startedAt"]
    assert started in issue["body"]
    assert str(configured) not in json.dumps(issue)

    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "blocked")})
    assert r.status == 200 and r.body["issue"]["title"] == "Blocked goal on https://example.com/shop/"


@needs_node
def test_draft_fix_issue_without_a_regression_test(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "2")  # codegen fails
    r = routes.draft_fix({"targetId": tid, "findingKey": _key(tid, "trap")})
    assert r.status == 200 and r.body["regressionTest"] is None
    assert "No regression test was generated" in r.body["issue"]["body"]


@needs_node
def test_patrol_draft_fix_tool_returns_the_issue(configured, monkeypatch):
    tid = add_target()
    _run(monkeypatch, tid, [TRAP], None)
    monkeypatch.setenv("FAKE_EXIT", "0")
    key = _key(tid, "trap")
    reply = mcp_server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                       "params": {"name": "patrol_draft_fix",
                                                  "arguments": {"targetId": tid, "findingKey": key}}})
    body = json.loads(reply["result"]["content"][0]["text"])
    assert body["issue"] == routes.draft_fix({"targetId": tid, "findingKey": key}).body["issue"]
