"""setupCommand in GET state (spec Requirement 40, issue #28)."""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

from backend import cli_runner, routes, setup_hint
from backend.tests.properties.test_property_38 import read_powershell


def test_script_path_is_the_shipped_script():
    assert setup_hint.SCRIPT_PATH.is_file()
    assert setup_hint.SCRIPT_PATH.name == "setup_tabquest.py"
    assert setup_hint.SCRIPT_PATH.parent.name == "scripts"


def test_windows_command_is_powershell_with_the_gateway_python():
    cmd = setup_hint.setup_command(windows=True)
    assert cmd.startswith("& '")
    assert read_powershell(cmd) == [sys.executable, str(setup_hint.SCRIPT_PATH), str(Path.home() / "tabquest")]


def test_posix_command_is_shell_quoted():
    cmd = setup_hint.setup_command(windows=False)
    assert shlex.split(cmd) == [sys.executable, str(setup_hint.SCRIPT_PATH), str(Path.home() / "tabquest")]


def test_powershell_quoting_examples():
    assert setup_hint.quote_powershell("C:\\Program Files\\x") == "'C:\\Program Files\\x'"
    assert setup_hint.quote_powershell("O'Brien") == "'O''Brien'"
    assert setup_hint.quote_powershell("a\u2019b") == "'a\u2019\u2019b'"
    assert setup_hint.quote_powershell("$env:HOME") == "'$env:HOME'"


def test_default_follows_the_gateway_os(monkeypatch):
    monkeypatch.setattr(setup_hint, "gateway_is_windows", lambda: True)
    assert setup_hint.setup_command().startswith("& '")
    monkeypatch.setattr(setup_hint, "gateway_is_windows", lambda: False)
    assert not setup_hint.setup_command().startswith("& ")


def test_command_form_matches_this_os():
    # CI runs this on Windows, macOS and Linux: PowerShell form only on Windows.
    cmd = setup_hint.setup_command()
    if os.name == "nt":
        assert read_powershell(cmd)[1] == str(setup_hint.SCRIPT_PATH)
    else:
        assert shlex.split(cmd)[1] == str(setup_hint.SCRIPT_PATH)


def test_state_has_setup_command_while_the_cli_is_missing(data_dir, monkeypatch):
    monkeypatch.delenv("TABQUEST_HOME", raising=False)
    body = routes.state_read().body
    assert body["cliFound"] is False
    assert body["setupCommand"] == setup_hint.setup_command()


def test_state_has_setup_command_for_an_unbuilt_checkout(data_dir, tmp_path):
    assert routes.state_write({"tabquestHome": str(tmp_path)}).status == 200
    body = routes.state_read().body
    assert body["cliProblem"]["code"] == cli_runner.CliError.CLI_NOT_BUILT
    assert body["setupCommand"] == setup_hint.setup_command()


def test_state_has_no_setup_command_while_the_cli_is_found(configured):
    body = routes.state_read().body
    assert body["cliFound"] is True
    assert "setupCommand" not in body


def test_backend_never_runs_the_setup_script():
    backend = Path(routes.__file__).resolve().parent
    for py in backend.glob("*.py"):
        text = py.read_text(encoding="utf-8")
        if py.name == "setup_hint.py":
            assert "subprocess" not in text and "urllib" not in text and "socket" not in text
        else:
            assert "setup_tabquest" not in text, py.name
