"""README doc tests (spec patrol-readme, Properties 1-4, issues #9 and #16)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from hypothesis import given, settings, strategies as st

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


# spec patrol-readme Requirement 4.5, Property 4: no C0 control characters in Markdown.
_ALLOWED_CONTROLS = {"\t", "\n", "\r"}
_SKIP_DIRS = {"node_modules", ".git", ".venv", ".hypothesis", ".pytest_cache"}


def control_characters(text: str) -> list[tuple[int, int, int]]:
    """(line, column, code point) of each C0 control other than tab, LF and CR; both 1-based."""
    hits = []
    for line_no, line in enumerate(text.split("\n"), start=1):
        for col, ch in enumerate(line, start=1):
            if ord(ch) < 32 and ch not in _ALLOWED_CONTROLS:
                hits.append((line_no, col, ord(ch)))
    return hits


def _markdown_files() -> list[Path]:
    return sorted(
        p for p in ROOT.rglob("*.md") if not _SKIP_DIRS.intersection(p.relative_to(ROOT).parts)
    )


def test_markdown_has_no_control_characters():
    files = _markdown_files()
    assert ROOT / "README.md" in files
    assert ROOT / ".kiro" / "specs" / "patrol-readme" / "requirements.md" in files, "nested Markdown must be scanned too"
    found = [
        f"{p.relative_to(ROOT).as_posix()}:{line}:{col} U+{cp:04X}"
        for p in files
        for line, col, cp in control_characters(p.read_text(encoding="utf-8"))
    ]
    assert found == []


_clean_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",), min_codepoint=32) | st.sampled_from(["\t", "\n", "\r"]),
    max_size=80,
)
# Written from Requirement 4.5, not from _ALLOWED_CONTROLS, so a mutant of that set cannot hide here.
_bad_control = st.sampled_from([chr(c) for c in [*range(0, 9), 11, 12, *range(14, 32)]])


@settings(max_examples=200)
@given(_clean_text, st.data())
def test_control_characters_finds_every_insertion(text, data):
    assert control_characters(text) == []
    pos = data.draw(st.integers(0, len(text)), label="pos")
    bad = data.draw(st.lists(_bad_control, min_size=1, max_size=3), label="bad")
    before = text[:pos]
    line = before.count("\n") + 1
    col = len(before) - (before.rfind("\n") + 1) + 1
    expected = [(line, col + i, ord(ch)) for i, ch in enumerate(bad)]
    assert control_characters(before + "".join(bad) + text[pos:]) == expected
