"""README doc tests (spec patrol-readme, Properties 1-3, issue #9)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from backend import mcp_server, routes

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
MANIFEST = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))

# Phrases that would say or imply the paused cron runs.
RUNNING_PHRASES = ("runs nightly", "nightly patrols run", "patrols nightly", "nightly keyboard-trap patrols")


def _section(title: str) -> str:
    return _section_from(README, title)


def readme_routes(text: str) -> set[tuple[str, str]]:
    found = set()
    for cell in re.findall(r"^\|\s*`([^`]+)`\s*(?:/\s*`([^`]+)`\s*)?\|", _section_from(text, "Routes"), re.M):
        for item in cell:
            m = re.match(r"(GET|POST|PUT|PATCH|DELETE)\s+([^?\[\s]+)", item)
            if m:
                found.add((m.group(1), m.group(2)))
    return found


def _section_from(text: str, title: str) -> str:
    m = re.search(rf"^## {re.escape(title)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    assert m, f"no '## {title}' section"
    return m.group(1)


def test_routes_table_matches_registered_routes():
    registered = {(r.method, r.path.lstrip("/")) for r in routes.build_routes()}
    assert readme_routes(README) == registered


def test_paused_cron_is_described_as_paused():
    paused = [c for c in MANIFEST.get("crons", []) if c.get("enabled") is False]
    assert paused, "app.json ships no paused cron; update this test with the README"
    body = _section("Nightly patrol").lower()
    assert re.search(r"ships \**paused", body), "say that the cron ships paused"
    assert "never" in body
    lowered = README.lower()
    for phrase in RUNNING_PHRASES:
        assert phrase not in lowered, phrase


def test_local_links_exist():
    targets = re.findall(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", README)
    local = [t for t in targets if not re.match(r"^(https?:|mailto:|#)", t)]
    assert local, "the README should link at least one local file (screenshots, specs)"
    missing = [t for t in local if not (ROOT / t.split("#")[0]).exists()]
    assert missing == []


def test_agent_tools_table_matches_the_server():
    """spec tabquest-patrol Requirement 27.1: the README lists exactly the MCP server's tools."""
    body = _section("Agent tools")
    listed = re.findall(r"^\|\s*`(patrol_[a-z_]+)`\s*\|", body, re.M)
    assert listed == [t["name"] for t in mcp_server.TOOLS]
    auto = {name for name, yes in re.findall(r"^\|\s*`(patrol_[a-z_]+)`\s*\|[^|]*\|\s*(yes)\b", body, re.M)}
    agent = json.loads((ROOT / "agents" / "patrol.json").read_text(encoding="utf-8"))
    assert auto == {a.split("/", 1)[1] for a in agent["allowedTools"]}
