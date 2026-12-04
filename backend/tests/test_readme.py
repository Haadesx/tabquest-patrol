"""README and docs/ doc tests (spec patrol-readme, Properties 1-9, issues #9, #16, #18, #20, #30)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend import mcp_server, routes

ROOT = Path(__file__).resolve().parents[2]
README = (ROOT / "README.md").read_text(encoding="utf-8")
MANIFEST = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))

# Requirement 8.3: the pages that hold the sections moved out of the README (issue #30).
DOCS = ROOT / "docs"
WALKTHROUGH = DOCS / "WALKTHROUGH.md"
REFERENCE = DOCS / "REFERENCE.md"
KIRO_BUILD = DOCS / "KIRO_BUILD.md"
DEVELOPMENT = DOCS / "DEVELOPMENT.md"
PAGES = (WALKTHROUGH, REFERENCE, KIRO_BUILD, DEVELOPMENT)

# Phrases that would say or imply the paused cron runs.
RUNNING_PHRASES = ("runs nightly", "nightly patrols run", "patrols nightly", "nightly keyboard-trap patrols")


def _read(path: Path) -> str:
    assert path.is_file(), f"{path.relative_to(ROOT).as_posix()} is missing"
    return path.read_text(encoding="utf-8")


def _section(title: str) -> str:
    return _section_from(README, title)


def doc_section(path: Path, title: str) -> str:
    """A '## title' section of a docs/ page (Requirement 8.3)."""
    return _section_from(_read(path), title)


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
    assert readme_routes(_read(REFERENCE)) == registered


def test_paused_cron_is_described_as_paused():
    paused = [c for c in MANIFEST.get("crons", []) if c.get("enabled") is False]
    assert paused, "app.json ships no paused cron; update this test with the README"
    body = doc_section(REFERENCE, "Nightly patrol")
    lowered = body.lower()
    assert re.search(r"ships \**paused", lowered), "say that the cron ships paused"
    # Requirement 1.1 since #40: what ran on a schedule, with its record, and that 03:00 was not watched.
    record = "evidence/cron-scheduled-run.md"
    assert f"]({record})" in body and (DOCS / record).is_file(), "link the scheduled-run record"
    assert "03:00" in body and "not been watched" in lowered
    assert "never been seen patrolling on its schedule" not in lowered
    for text in (README, *(_read(p) for p in PAGES)):
        lowered = text.lower()
        for phrase in RUNNING_PHRASES:
            assert phrase not in lowered, phrase


def _local_links(text: str) -> list[str]:
    targets = re.findall(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", text)
    return [t for t in targets if not re.match(r"^(https?:|mailto:|#)", t)]


def test_local_links_exist():
    """Each relative link resolves from the folder of the file it is in (Requirement 8.4)."""
    assert _local_links(README), "the README should link at least one local file (screenshots, specs)"
    missing = []
    for page in (ROOT / "README.md", *PAGES):
        for t in _local_links(_read(page)):
            if not (page.parent / t.split("#")[0]).exists():
                missing.append(f"{page.relative_to(ROOT).as_posix()}: {t}")
    assert missing == []


def test_agent_tools_table_matches_the_server():
    """spec tabquest-patrol Requirement 27.1: the reference lists exactly the MCP server's tools."""
    body = doc_section(REFERENCE, "Agent tools")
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


# spec patrol-readme Requirements 5 and 6, Properties 5-7 (issue #18).
_FENCE = re.compile(r"^\s*```")


def code_lines(text: str) -> list[str]:
    """Stripped non-empty lines inside fenced code blocks, in order."""
    out, inside = [], False
    for line in text.splitlines():
        if _FENCE.match(line):
            inside = not inside
            continue
        if inside and line.strip():
            out.append(line.strip())
    return out


def _heading_index(title: str) -> int:
    m = re.search(rf"^## {re.escape(title)}\s*$", README, re.M)
    assert m, f"no '## {title}' section"
    return m.start()


def test_quick_start_is_near_the_top():
    image = re.search(r"^!\[", README, re.M)
    assert image, "no image in the README"
    assert image.start() < _heading_index("Quick start") < _heading_index("Features")
    body = _section("Quick start")
    steps = [int(n) for n in re.findall(r"^(\d+)\. ", body, re.M)]
    assert 3 <= len(steps) <= 5 and steps == list(range(1, len(steps) + 1)), steps
    assert "(docs/WALKTHROUGH.md)" in body


def test_quick_start_commands_are_in_the_walkthrough():
    quick = code_lines(_section("Quick start"))
    assert quick, "the quick start has no commands"
    walkthrough = set(code_lines(doc_section(WALKTHROUGH, "Try it: a judge's walkthrough")))
    assert [line for line in quick if line not in walkthrough] == []


_prose_line = st.text(
    alphabet=st.characters(min_codepoint=32, max_codepoint=126, blacklist_characters="`"), max_size=30
)
_block = st.tuples(
    st.sampled_from(["", "powershell", "bash"]),
    st.lists(st.tuples(st.sampled_from(["", "   ", "\t"]), _prose_line).map("".join), max_size=4),
)


@settings(max_examples=200)
@given(
    st.lists(st.one_of(st.tuples(st.just("prose"), _prose_line), st.tuples(st.just("code"), _block)), max_size=6),
    st.sampled_from(["", "   "]),
)
def test_code_lines_reads_exactly_the_fenced_lines(parts, fence_indent):
    lines, expected = [], []
    for kind, value in parts:
        if kind == "prose":
            lines.append(value)
        else:
            lang, body = value
            lines += [fence_indent + "```" + lang, *body, fence_indent + "```"]
            expected += [b.strip() for b in body if b.strip()]
    assert code_lines("\n".join(lines)) == expected


_KIRO_ARTIFACTS = (
    ".kiro/steering/",
    ".kiro/hooks/",
    "agents/patrol.json",
    "skills/keyboard-trap-triage/SKILL.md",
    "docs/KIRO_LOG.md",
)


def test_kiro_section_links_every_artifact():
    body = _section("How Kiro built this")
    links = set(re.findall(r"\]\(([^)\s#]+)", body))
    specs = sorted(f".kiro/specs/{p.name}/" for p in (ROOT / ".kiro" / "specs").iterdir() if p.is_dir())
    assert len(specs) >= 3
    missing = [p for p in (*_KIRO_ARTIFACTS, *specs) if p not in links]
    assert missing == []


def test_development_lists_every_doc_test():
    body = doc_section(DEVELOPMENT, "Development")
    m = re.search(r"against the code:\s*\n((?:- .*\n?)+)", body)
    assert m, "no list of doc tests in Development"
    bullets = [line for line in m.group(1).splitlines() if line.startswith("- ")]
    tests = re.findall(r"^def (test_\w+)\(", Path(__file__).read_text(encoding="utf-8"), re.M)
    assert len(bullets) == len(tests), (len(bullets), tests)

# spec patrol-readme Requirement 7, Property 8 (issue #20): the always-included steering matches the code.
STEERING = ROOT / ".kiro" / "steering"


def _structure() -> str:
    return (STEERING / "structure.md").read_text(encoding="utf-8")


def _layout_lines() -> list[str]:
    m = re.search(r"^```[^\n]*\n(.*?)^```", _structure(), re.M | re.S)
    assert m, "structure.md has no layout block"
    return [line for line in m.group(1).splitlines() if line.strip()]


def test_steering_layout_matches_the_repo():
    ignored = {line.strip() for line in (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()}
    listed, missing = set(), []
    for line in _layout_lines():
        path = line.split()[0]
        listed.add(path)
        if not (ROOT / path).exists() and not (path in ignored and "local" in line):
            missing.append(path)
    assert missing == []
    modules = {f"backend/{p.name}" for p in (ROOT / "backend").glob("*.py") if p.name != "__init__.py"}
    assert len(modules) >= 5
    assert sorted(modules - listed) == []


def test_steering_routes_match_registered_routes():
    line = next(line for line in _structure().splitlines() if line.startswith("- Routes live under"))
    names = re.findall(r"`([^`]+)`", line)[1:]
    assert set(names) == {r.path.lstrip("/") for r in routes.build_routes()}


def test_steering_describes_the_current_agent():
    agent_line = next(line for line in _layout_lines() if line.startswith("agents/patrol.json"))
    assert "MCP" in agent_line
    for p in sorted(STEERING.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"(agent|cron)[^.\n]*calls the app routes", text), p.name
        assert "GET .../state" not in text, p.name
    if all(c.get("enabled") is False for c in MANIFEST.get("crons", [])):
        assert "schedules" not in (STEERING / "product.md").read_text(encoding="utf-8")


# v1.9 (issue #28): the spec range named in "How Kiro built this" and the setup script pin.
def test_readme_names_the_specs_last_requirement():
    spec = (ROOT / ".kiro" / "specs" / "tabquest-patrol" / "requirements.md").read_text(encoding="utf-8")
    last = max(int(n) for n in re.findall(r"^### Requirement (\d+):", spec, re.M))
    m = re.search(r"the app, Requirements 1 to (\d+);", README)
    assert m and int(m.group(1)) == last, (m and m.group(1), last)


def test_readme_matches_the_setup_script_pin():
    from backend.tests import setup_script

    script = setup_script.load()
    walkthrough = doc_section(WALKTHROUGH, "Try it: a judge's walkthrough")
    assert script.PINNED_REF[:7] in walkthrough and script.PINNED_LABEL in walkthrough
    assert "One-command setup" in _section("Quick start")


# spec patrol-readme Requirement 8, Property 9 (issue #30): a front page for judges.
README_MAX_LINES = 150
FRONT_PAGE_ORDER = ("Why it matters", "Quick start", "Features", "How Kiro built this", "Limits")


def test_readme_is_a_short_front_page_in_order():
    assert len(README.splitlines()) <= README_MAX_LINES, len(README.splitlines())
    intro = README[: README.index("\n## ")]
    assert "**Who it is for:**" in intro, "say what Patrol is and who it is for before the first section"
    positions = [_heading_index(t) for t in FRONT_PAGE_ORDER]
    assert positions == sorted(positions), FRONT_PAGE_ORDER
    image = re.search(r"^!\[", README, re.M)
    assert image and _heading_index("Why it matters") < image.start() < _heading_index("Quick start")


def test_readme_links_every_docs_page():
    links = {t.split("#")[0] for t in _local_links(README)}
    assert [p.relative_to(ROOT).as_posix() for p in PAGES if p.relative_to(ROOT).as_posix() not in links] == []


def test_kiro_section_names_the_mcp_server_and_limits_are_honest():
    kiro = _section("How Kiro built this")
    assert "backend/mcp_server.py" in kiro and "mcpServers" in kiro
    limits = _section("Limits").lower()
    for needed in ("bounded keyboard audit", "compliance", "paused", "windows"):
        assert needed in limits, needed


def _ci_operating_systems() -> set[str]:
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    found = set()
    for row in re.findall(r"^\s*os:\s*\[([^\]]*)\]", ci, re.M):
        found |= {x.strip() for x in row.split(",") if x.strip()}
    return found


def test_platform_statements_match_ci():
    systems = _ci_operating_systems()
    assert {"ubuntu-latest", "windows-latest", "macos-latest"} <= systems, systems
    platforms = doc_section(REFERENCE, "Platforms")
    assert [s for s in sorted(systems) if f"`{s}`" not in platforms] == []
    if "windows-latest" in systems:
        for p in (ROOT / "README.md", *sorted(DOCS.glob("*.md"))):
            text = p.read_text(encoding="utf-8").lower()
            for phrase in ("windows is unverified", "windows is not verified"):
                assert phrase not in text, f"{p.relative_to(ROOT).as_posix()}: {phrase}"
