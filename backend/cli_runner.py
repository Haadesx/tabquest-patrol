"""Runs the TabQuest CLI as a child process. The only process this app starts.

    node <TABQUEST_HOME>/packages/cli/dist/bin.js explore <task.json> --base <url> --out <trace.json>
    node <TABQUEST_HOME>/packages/cli/dist/bin.js codegen <trace.json> --out <dir>

Always an argument list, ``shell=False`` and a timeout. Only the CLI explores a page.
"""

from __future__ import annotations

import os
import shutil
import signal
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

MAX_OUTPUT_BYTES = 64 * 1024
CLI_RELATIVE = Path("packages") / "cli" / "dist" / "bin.js"
TERMINATE_GRACE_S = 3.0


class CliError(Exception):
    """A preflight failure. ``code`` is one of the constants below."""

    TABQUEST_HOME_UNSET = "tabquest-home-unset"
    CLI_NOT_BUILT = "cli-not-built"
    NODE_MISSING = "node-missing"

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class CliPaths:
    node: str
    bin_js: str


@dataclass(frozen=True)
class CliResult:
    exit_code: int | None  # None when the process was terminated on timeout
    timed_out: bool
    output: str
    truncated_bytes: int  # bytes of output that were cut off


def resolve_cli(tabquest_home: str | None) -> CliPaths:
    """Check TABQUEST_HOME, the built CLI and ``node``. Raises :class:`CliError`."""
    if not tabquest_home or not str(tabquest_home).strip():
        raise CliError(
            CliError.TABQUEST_HOME_UNSET,
            "TABQUEST_HOME is not set. Set it to a built TabQuest checkout through the "
            "state route (or the Patrol log setup panel) or the TABQUEST_HOME environment variable.",
        )
    bin_js = Path(tabquest_home) / CLI_RELATIVE
    if not bin_js.is_file():
        raise CliError(
            CliError.CLI_NOT_BUILT,
            "The TabQuest CLI is not built: packages/cli/dist/bin.js is missing under "
            "TABQUEST_HOME. To build it, open a terminal in the TabQuest checkout that "
            "TABQUEST_HOME points at and run pnpm install --frozen-lockfile, then pnpm build.",
        )
    node = shutil.which("node")
    if not node:
        raise CliError(
            CliError.NODE_MISSING,
            "Node.js is required to run the TabQuest CLI, and node was not found on PATH.",
        )
    return CliPaths(node=node, bin_js=str(bin_js))


_inflight: set[subprocess.Popen] = set()
_inflight_lock = threading.Lock()


def _kill(proc: subprocess.Popen) -> None:
    """Terminate, then kill after a grace period."""
    if proc.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
    except (OSError, ProcessLookupError):
        pass
    try:
        proc.wait(timeout=TERMINATE_GRACE_S)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (OSError, ProcessLookupError):
        pass
    try:
        proc.wait(timeout=TERMINATE_GRACE_S)
    except subprocess.TimeoutExpired:
        pass


def terminate_all() -> int:
    """Terminate every in-flight CLI process (for ``on_shutdown``). Returns the count."""
    with _inflight_lock:
        procs = list(_inflight)
    for p in procs:
        _kill(p)
    return len(procs)


def inflight_count() -> int:
    with _inflight_lock:
        return len(_inflight)


def _run(cli: CliPaths, args: list[str], timeout_s: float) -> CliResult:
    argv = [cli.node, cli.bin_js, *args]
    kwargs: dict = {"shell": False, "stdin": subprocess.DEVNULL, "stderr": subprocess.STDOUT}
    if os.name == "posix":
        kwargs["start_new_session"] = True
    with tempfile.TemporaryFile() as sink:
        proc = subprocess.Popen(argv, stdout=sink, **kwargs)
        with _inflight_lock:
            _inflight.add(proc)
        timed_out = False
        try:
            try:
                proc.wait(timeout=timeout_s)
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill(proc)
        finally:
            with _inflight_lock:
                _inflight.discard(proc)
        size = sink.seek(0, os.SEEK_END)
        sink.seek(0)
        data = sink.read(MAX_OUTPUT_BYTES)
    return CliResult(
        exit_code=None if timed_out else proc.returncode,
        timed_out=timed_out,
        output=data.decode("utf-8", errors="replace"),
        truncated_bytes=max(0, size - MAX_OUTPUT_BYTES),
    )


def run_explore(
    task_path: str | Path,
    base_origin: str,
    trace_path: str | Path,
    timeout_s: float,
    *,
    cli: CliPaths,
) -> CliResult:
    """``explore <task.json> --base <origin> --out <trace.json>``."""
    return _run(
        cli,
        ["explore", str(task_path), "--base", base_origin, "--out", str(trace_path)],
        timeout_s,
    )


def run_codegen(
    trace_path: str | Path,
    out_dir: str | Path,
    timeout_s: float,
    *,
    cli: CliPaths,
) -> CliResult:
    """``codegen <trace.json> --out <dir>``."""
    return _run(cli, ["codegen", str(trace_path), "--out", str(out_dir)], timeout_s)
