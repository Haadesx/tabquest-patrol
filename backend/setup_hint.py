"""The one-command setup line that ``GET state`` shows while the CLI is missing.

Spec Requirement 40 (issue #28). The Backend only builds this text; it never runs
``scripts/setup_tabquest.py`` and makes no network request. The person copies the
command from the setup panel into a terminal.
"""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "setup_tabquest.py"


PS_QUOTES = "'\u2018\u2019\u201a\u201b"  # PowerShell ends a single-quoted string at any of these


def quote_powershell(part: str) -> str:
    """One PowerShell argument in single quotes: no expansion. Every quote character that
    PowerShell reads as a single quote (the ASCII one and the four typographic ones) is doubled."""
    return "'" + "".join(ch * 2 if ch in PS_QUOTES else ch for ch in part) + "'"


def quote_posix(part: str) -> str:
    return shlex.quote(part)


def format_command(parts: list[str], windows: bool) -> str:
    """A command line for PowerShell (``& 'a' 'b'``) or a POSIX shell (``a b``, each quoted)."""
    if windows:
        return "& " + " ".join(quote_powershell(p) for p in parts)
    return " ".join(quote_posix(p) for p in parts)


def default_destination() -> str:
    return str(Path.home() / "tabquest")


def gateway_is_windows() -> bool:
    return os.name == "nt"


def setup_command(windows: bool | None = None) -> str:
    """The command for the gateway's own Python, the installed script and the default folder."""
    if windows is None:
        windows = gateway_is_windows()
    return format_command([sys.executable, str(SCRIPT_PATH), default_destination()], windows)
