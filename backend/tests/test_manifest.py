"""Manifest, agent, skill and UI source checks (task 12.1)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))

ALLOWED_TOP = {
    "name", "version", "displayName", "description", "author", "license", "minKiroCrewVersion",
    "tags", "agents", "skills", "crons", "ui", "setup", "mcpServers", "backend", "permissions", "dependencies",
    "platform",
}
ALLOWED_CRON = {"name", "cron_expr", "agent", "enabled", "silent", "message"}


def test_sdk_validate_zero_errors():
    sdk = pytest.importorskip("kirocrew_client", reason="kirocrew_client (AppManifest) is not installed here")
    assert sdk.AppManifest.from_dict(MANIFEST).validate() == []


def test_only_known_fields():
    assert set(MANIFEST) <= ALLOWED_TOP
    assert "type" not in MANIFEST["backend"]
    assert "entryPoint" not in MANIFEST["backend"]


def test_mcp_server_entry():
    """Requirements 1.6 and 23.1 (v1.3): exactly the Patrol MCP server, started from the app."""
    assert MANIFEST["mcpServers"] == {
        "patrol": {"command": "python3", "args": ["backend/mcp_launch.py"], "timeout": 600000}
    }
    launch = MANIFEST["mcpServers"]["patrol"]["args"][0]
    assert _inside_root(launch) and (ROOT / launch).is_file()


def _inside_root(rel: str) -> bool:
    p = Path(rel)
    return not p.is_absolute() and ".." not in p.parts and (ROOT / p).resolve().is_relative_to(ROOT)


def test_paths_relative_and_inside_root():
    paths = list(MANIFEST["agents"]) + list(MANIFEST["skills"]) + [MANIFEST["ui"]["entry"]]
    for rel in paths:
        assert _inside_root(rel), rel
    for rel in MANIFEST["agents"]:
        assert (ROOT / rel).is_file()
    for rel in MANIFEST["skills"]:
        assert (ROOT / rel / "SKILL.md").is_file()


def test_ui_entry_resolves_under_ui_dir():
    """Requirement 1.13: Crew serves the bundle from /apps/<name>/ui/<entry>, so ui.entry is relative to ui/."""
    entry = MANIFEST["ui"]["entry"]
    assert Path(entry).parts[0] != "ui", f"ui.entry {entry!r} would resolve to ui/{entry}"
    assert (ROOT / "ui" / entry).resolve() == (ROOT / "ui" / "dist" / "index.mjs").resolve()
    assert (ROOT / "ui" / entry).is_file(), f"ui/{entry} is not committed"


def test_hooks_exist():
    hooks_src = (ROOT / "backend" / "app_hooks.py").read_text(encoding="utf-8")
    for key in ("routes", "on_startup", "on_shutdown"):
        module, func = MANIFEST["backend"]["hooks"][key].split(":")
        assert module == "backend.app_hooks"
    assert "def register_routes" in hooks_src
    assert "async def on_startup" in hooks_src
    assert "async def on_shutdown" in hooks_src
    assert MANIFEST["backend"]["hooks"]["routes"].endswith(":register_routes")


def test_dependencies_and_platform():
    assert "node" in MANIFEST["dependencies"]["optionalCommands"]
    assert set(MANIFEST["platform"]["os"]) == {"macos", "linux", "windows"}
    assert MANIFEST["permissions"]["network"] is False
    assert MANIFEST["ui"]["pages"][0]["label"] == "Patrol log"


def test_cron():
    (cron,) = MANIFEST["crons"]
    assert set(cron) <= ALLOWED_CRON
    assert cron["name"] == "nightly-patrol"
    assert cron["cron_expr"] == "0 3 * * *"
    assert "every" not in cron
    assert cron["enabled"] is False
    assert cron["silent"] is True
    assert cron["agent"] == "patrol"
    message = cron["message"]
    # Requirements 5.4, 15.14, 24.5 (v1.3): tools in order; the app, not the agent, notifies.
    order = [message.index(tool) for tool in ("patrol_state", "patrol_run", "patrol_report")]
    assert order == sorted(order)
    assert "delivers the Crew notifications" in message and "send no notification" in message
    assert "send_notification" not in message
    assert "/api/apps/" not in message and "curl" not in message


def _texts() -> dict[str, str]:
    files = [ROOT / "app.json", ROOT / "agents" / "patrol.json", ROOT / "skills" / "keyboard-trap-triage" / "SKILL.md"]
    files += [p for p in (ROOT / "ui" / "src").rglob("*") if p.suffix in {".ts", ".tsx"}]
    return {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8") for p in files}


_CONCLUSION = re.compile(r"(WCAG[- ]compliant|\bis accessible\b|\bare accessible\b)", re.I)
_NEGATION = re.compile(r"\b(never|not|no)\b", re.I)


def test_no_compliance_conclusions():
    for name, text in _texts().items():
        for sentence in re.split(r"(?<=[.!?\n])\s*", text):
            if _CONCLUSION.search(sentence):
                assert _NEGATION.search(sentence), f"{name}: {sentence!r}"


def test_no_trace_text_in_prompt_or_cron():
    """The prompt and cron message are static: no template placeholders for trace fields."""
    agent = json.loads((ROOT / "agents" / "patrol.json").read_text(encoding="utf-8"))
    for text in (agent["prompt"], MANIFEST["crons"][0]["message"]):
        assert not re.search(r"\{\{|\$\{|\{(explanation|container|title|label)\}", text)
