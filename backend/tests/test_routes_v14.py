"""v1.4 route checks (issue #13): the CLI tail in an error message has no terminal escapes."""

from __future__ import annotations

from backend import routes
from backend.tests.route_helpers import add_target, needs_node


@needs_node
def test_error_message_has_no_ansi_escapes(configured, monkeypatch):
    tid = add_target()
    monkeypatch.setenv("FAKE_EXIT", "2")
    monkeypatch.setenv("FAKE_OUTPUT_TEXT", "explore failed\nCall log:\n\x1b[2m  - navigating\x1b[22m\r\n")
    r = routes.run_targets({"targetId": tid})
    (result,) = r.body["results"]
    assert result["status"] == "error"
    assert "\x1b" not in result["message"] and "\r" not in result["message"]
    assert result["message"].endswith("explore failed\nCall log:\n  - navigating")
