"""Shared helpers for the Setup_Script tests (spec Requirement 39)."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "setup_tabquest.py"

FAKE_TOOLS = {"git": "git-path", "node": "node-path", "pnpm": "pnpm-path"}


def load():
    if "setup_tabquest" in sys.modules:
        return sys.modules["setup_tabquest"]
    spec = importlib.util.spec_from_file_location("setup_tabquest", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["setup_tabquest"] = module  # dataclasses look the module up here
    spec.loader.exec_module(module)
    return module


def fake_which(name: str) -> Optional[str]:
    return FAKE_TOOLS.get(name)


class Recorder:
    """A runner that records every call. Real git runs for real when ``real_git`` is set;
    everything else returns ``codes[key]`` (default 0) and prints nothing."""

    def __init__(self, node_version: str = "v22.11.0", real_git: bool = False, fail: Optional[dict] = None):
        self.calls: list[tuple[tuple[str, ...], Optional[Path], bool]] = []
        self.node_version = node_version
        self.real_git = real_git
        self.fail = fail or {}

    def __call__(self, argv: Sequence[str], cwd: Optional[Path], capture: bool) -> tuple[int, str]:
        assert isinstance(argv, (list, tuple)) and all(isinstance(a, str) for a in argv), argv
        self.calls.append((tuple(argv), cwd, capture))
        if tuple(argv[:2]) == ("node-path", "--version"):
            return 0, self.node_version + "\n"
        if argv[0] == "git-path" and self.real_git:
            real = shutil.which("git")
            assert real, "git must be on PATH for these tests"
            proc = subprocess.run(
                [real, *argv[1:]], cwd=cwd, shell=False, capture_output=True, text=True, check=False
            )
            return proc.returncode, (proc.stdout + proc.stderr) if capture else ""
        for needle, code in self.fail.items():
            if needle in argv:
                return code, ""
        return 0, ""

    def commands(self) -> list[tuple[str, ...]]:
        """The calls that are not read-only probes (version check and git inspection)."""
        out = []
        for argv, _cwd, capture in self.calls:
            if capture:
                continue
            out.append(argv)
        return out


def git(*args: str, cwd: Path) -> str:
    real = shutil.which("git")
    assert real
    proc = subprocess.run(
        [real, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
        cwd=cwd, shell=False, capture_output=True, text=True, check=True,
    )
    return proc.stdout.strip()


def make_origin(root: Path, commits: int = 1) -> tuple[Path, list[str]]:
    """A local repository standing in for TabQuest, with ``commits`` commits."""
    origin = root / "origin"
    origin.mkdir()
    git("init", "-q", cwd=origin)
    shas = []
    for i in range(commits):
        (origin / "package.json").write_text(f'{{"name": "tq", "i": {i}}}\n', encoding="utf-8")
        git("add", "package.json", cwd=origin)
        git("commit", "-q", "-m", f"c{i}", cwd=origin)
        shas.append(git("rev-parse", "HEAD", cwd=origin))
    return origin, shas
