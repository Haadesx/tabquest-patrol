"""The patrol agent definition (v1.3, Requirement 26) and its link to the MCP server."""

from __future__ import annotations

import json
import re
from pathlib import Path

from backend import mcp_server

ROOT = Path(__file__).resolve().parents[2]
AGENT = json.loads((ROOT / "agents" / "patrol.json").read_text(encoding="utf-8"))
SERVER_REF = "@tabquest-patrol:patrol"
AUTO = {"patrol_state", "patrol_targets", "patrol_run", "patrol_report", "patrol_draft_fix"}


def test_tools_reach_the_app_only_through_its_server():
    assert AGENT["tools"] == [SERVER_REF, "@kirocrew-core", "fs_read", "thinking"]
    assert "execute_bash" not in AGENT["tools"]


def test_allowed_tools_are_the_unattended_set():
    allowed = AGENT["allowedTools"]
    # Requirement 26.2: the server's unattended tools, plus send_notification for the
    # Pending_Notification hand-off, and nothing else of kirocrew-core.
    assert "@kirocrew-core/send_notification" in allowed
    allowed = [a for a in allowed if a != "@kirocrew-core/send_notification"]
    assert all(a.startswith(SERVER_REF + "/") for a in allowed)
    names = {a.split("/", 1)[1] for a in allowed}
    assert names == AUTO
    assert "patrol_add_target" not in names
    # every allowed name is a tool the server lists
    assert names <= {t["name"] for t in mcp_server.TOOLS}


def test_prompt_forbids_raw_http_and_names_the_hand_off():
    prompt = AGENT["prompt"]
    assert "Never call the app's HTTP routes with curl" in prompt
    assert "Do not look for a credential" in prompt
    assert "pendingNotifications" in prompt and "send_notification" in prompt
    assert not re.search(r"https?://localhost", prompt)
    for tool in mcp_server.TOOLS:
        assert tool["name"] in prompt, tool["name"]


def test_skill_names_the_tools_not_the_routes():
    skill = (ROOT / "skills" / "keyboard-trap-triage" / "SKILL.md").read_text(encoding="utf-8")
    for verb in ("GET", "POST", "DELETE"):
        assert f"{verb} /api/apps/" not in skill
    assert "patrol_draft_fix" in skill and "pendingNotifications" in skill
