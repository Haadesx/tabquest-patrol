#!/usr/bin/env python3
"""One-command TabQuest setup for TabQuest Patrol (spec Requirement 39, issue #28).

Run it yourself in a terminal. The Patrol app never runs it and makes no network
requests; this script does the downloading:

    python setup_tabquest.py [DESTINATION]

It clones TabQuest at a pinned commit into DESTINATION (default: ``tabquest`` in
your home folder), runs ``pnpm install --frozen-lockfile`` and ``pnpm build``,
installs Playwright's Chromium, checks that the CLI runs and that Chromium
launches, and prints the TABQUEST_HOME value to paste into the Patrol log.

Safe to run again: a second run reuses its own checkout. It never deletes,
moves or overwrites a folder that was there before; a folder it does not
recognise is refused. Every process is started with an argument list and no
shell. Standard library only, Python 3.10 or later.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Sequence

REPO_URL = "https://github.com/Haadesx/Kiroween26.git"
PINNED_REF = "37007ca7c884723c596c2ffd45de3744aa9bd981"
PINNED_LABEL = "v1.0-submission"
MIN_NODE_MAJOR = 22
EXPLORER_PACKAGE = "@tabquest/explorer"
CLI_RELATIVE = Path("packages") / "cli" / "dist" / "bin.js"

# Run with ``node -e`` in packages/explorer: imports the checkout's own playwright,
# launches Chromium headless and closes it. A fixed string, never built from input.
BROWSER_CHECK = (
    "import('playwright')"
    ".then(async ({ chromium }) => { const b = await chromium.launch(); await b.close();"
    " console.log('Chromium launched and closed.') })"
    ".catch((e) => { console.error(String((e && e.message) || e)); process.exit(1) })"
)

TOOL_HELP = {
    "git": "git is needed to download TabQuest. Install it from https://git-scm.com/downloads",
    "node": (
        f"Node.js {MIN_NODE_MAJOR} or later is needed to build and run the TabQuest CLI. "
        "Install it from https://nodejs.org/"
    ),
    "pnpm": (
        "pnpm is needed to install and build TabQuest. With Node.js installed, run: "
        "corepack enable pnpm   (or: npm install -g pnpm)"
    ),
}

STEP_HINTS = {
    "browser": (
        "On Linux, Chromium may also need system libraries: run "
        f"pnpm --filter {EXPLORER_PACKAGE} exec playwright install-deps chromium "
        "in the TabQuest folder (it asks for sudo)."
    ),
}

# run(argv, cwd, capture) -> (exit code, captured output or "")
Runner = Callable[[Sequence[str], Optional[Path], bool], "tuple[int, str]"]
Which = Callable[[str], Optional[str]]


def default_run(argv: Sequence[str], cwd: Optional[Path], capture: bool) -> tuple[int, str]:
    """Start one process from an argument list, never through a shell."""
    try:
        proc = subprocess.run(
            list(argv),
            cwd=str(cwd) if cwd is not None else None,
            shell=False,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.STDOUT if capture else None,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError as exc:  # the program could not be started at all
        return 127, str(exc)
    return proc.returncode, proc.stdout or ""


@dataclass(frozen=True)
class Decision:
    action: str  # "clone", "resume", "reuse" or "refuse"
    reason: str = ""


@dataclass(frozen=True)
class Step:
    key: str
    label: str
    argv: tuple[str, ...]
    cwd: Optional[Path]


def parse_node_major(version_output: str) -> Optional[int]:
    """``v22.11.0`` -> 22. None when the text is not a Node version."""
    m = re.match(r"\s*v?(\d+)\.\d+", version_output)
    return int(m.group(1)) if m else None


def normalise_repo_url(url: str) -> str:
    """Compare repository URLs without the ``.git`` suffix, trailing slashes or case."""
    u = url.strip().replace("\\", "/")
    if u.lower().startswith("git@github.com:"):
        u = "https://github.com/" + u[len("git@github.com:"):]
    u = u.rstrip("/")
    if u.lower().endswith(".git"):
        u = u[:-4]
    return u.rstrip("/").lower()


def check_tools(run: Runner, which: Which) -> tuple[dict[str, str], list[str]]:
    """Find git, node and pnpm; check node's major version. Returns (paths, problems)."""
    tools: dict[str, str] = {}
    problems: list[str] = []
    for name in ("git", "node", "pnpm"):
        path = which(name)
        if path:
            tools[name] = path
        else:
            problems.append(f"{name} was not found on PATH. {TOOL_HELP[name]}")
    if "node" in tools:
        code, out = run([tools["node"], "--version"], None, True)
        major = parse_node_major(out) if code == 0 else None
        if major is None or major < MIN_NODE_MAJOR:
            shown = out.strip() or f"exit code {code}"
            problems.append(f"node --version printed {shown!r}. {TOOL_HELP['node']}")
    return tools, problems


def inspect_destination(
    dest: Path, run: Runner, git: str, url: str = REPO_URL, ref: str = PINNED_REF
) -> Decision:
    """Decide what to do with the Destination. Reads only; never changes it."""
    if not dest.exists():
        if os.path.lexists(dest):
            return Decision("refuse", f"{dest} is a broken link. Choose another folder.")
        return Decision("clone")
    if not dest.is_dir():
        return Decision("refuse", f"{dest} is a file, not a folder. Choose another folder.")
    names = {entry.name for entry in dest.iterdir()}
    if not names:
        return Decision("clone")
    if ".git" not in names:
        return Decision(
            "refuse",
            f"{dest} is not empty and is not a TabQuest checkout. This script never changes "
            "an existing folder. Choose another folder, for example a new one.",
        )
    git_c = [git, "-c", "core.fsmonitor=false", "-C", str(dest)]
    code, origin = run([*git_c, "remote", "get-url", "origin"], None, True)
    if code != 0 or normalise_repo_url(origin) != normalise_repo_url(url):
        return Decision(
            "refuse",
            f"{dest} is a git checkout of another repository ({origin.strip() or 'no origin'}). "
            "Choose another folder.",
        )
    code, listed = run([*git_c, "ls-files"], None, True)
    if names == {".git"} and code == 0 and not listed.strip():
        return Decision("resume")
    code, head = run([*git_c, "rev-parse", "--verify", "--quiet", "HEAD"], None, True)
    head = head.strip().lower() if code == 0 else ""
    if head == ref.lower():
        return Decision("reuse")
    return Decision(
        "refuse",
        f"{dest} is a TabQuest checkout at {head[:7] or 'no commit'}, but this script builds "
        f"{ref[:7]} ({PINNED_LABEL}). It does not move your checkout. Choose another folder, "
        f"or run  git checkout --detach {ref[:7]}  in that folder first.",
    )


def plan_steps(
    dest: Path, action: str, tools: dict[str, str], url: str = REPO_URL, ref: str = PINNED_REF
) -> list[Step]:
    """The ordered steps for a clone, resume or reuse of the Destination."""
    git, node, pnpm = tools["git"], tools["node"], tools["pnpm"]
    steps: list[Step] = []
    if action == "clone":
        steps.append(Step("clone", "Download TabQuest", (git, "clone", "--no-checkout", url, str(dest)), None))
    if action in ("clone", "resume"):
        steps.append(
            Step("checkout", f"Check out {PINNED_LABEL} ({ref[:7]})",
                 (git, "-C", str(dest), "checkout", "--detach", ref), None)
        )
    steps += [
        Step("install", "Install dependencies", (pnpm, "install", "--frozen-lockfile"), dest),
        Step("build", "Build TabQuest", (pnpm, "build"), dest),
        Step("browser", "Install Playwright's Chromium",
             (pnpm, "--filter", EXPLORER_PACKAGE, "exec", "playwright", "install", "chromium"), dest),
        Step("verify-cli", "Check that the TabQuest CLI runs", (node, str(dest / CLI_RELATIVE), "--help"), dest),
        Step("verify-browser", "Check that Chromium launches", (node, "-e", BROWSER_CHECK),
             dest / "packages" / "explorer"),
    ]
    return steps


def _parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="setup_tabquest.py",
        description=(
            f"Download TabQuest at {PINNED_LABEL} ({PINNED_REF[:7]}), build it, install "
            "Playwright's Chromium and print the TABQUEST_HOME value for TabQuest Patrol."
        ),
    )
    parser.add_argument(
        "destination",
        nargs="?",
        default=str(Path.home() / "tabquest"),
        help="folder to set up: missing or empty, or this script's earlier checkout "
        "(default: tabquest in your home folder)",
    )
    return parser.parse_args(list(argv))


def say(line: str) -> None:
    # flush, so each line appears before the output of the step it introduces
    print(line, flush=True)


def main(
    argv: Sequence[str],
    run: Runner = default_run,
    which: Which = shutil.which,
    out: Callable[[str], None] = say,
    url: str = REPO_URL,
    ref: str = PINNED_REF,
) -> int:
    args = _parse_args(argv)
    dest = Path(args.destination).expanduser().resolve()
    out(f"TabQuest setup for TabQuest Patrol: {PINNED_LABEL} ({ref[:7]}) into {dest}")

    tools, problems = check_tools(run, which)
    if problems:
        for problem in problems:
            out(f"Cannot start: {problem}")
        out("Nothing was changed.")
        return 2

    decision = inspect_destination(dest, run, tools["git"], url, ref)
    if decision.action == "refuse":
        out(f"Cannot use this folder: {decision.reason}")
        out("Nothing was changed.")
        return 2
    if decision.action == "reuse":
        out("Found this script's earlier checkout there; reusing it.")
    elif decision.action == "resume":
        out("Found an unfinished download there; finishing it.")

    steps = plan_steps(dest, decision.action, tools, url, ref)
    for number, step in enumerate(steps, 1):
        out(f"[{number}/{len(steps)}] {step.label}")
        code, _ = run(step.argv, step.cwd, False)
        if code != 0:
            out(f"Step {number} failed: {step.label} (exit code {code}).")
            out("Command: " + " ".join(step.argv))
            if step.key in STEP_HINTS:
                out(STEP_HINTS[step.key])
            out(
                "Nothing was deleted. Fix the problem and run this script again with the same "
                "folder; it reuses what is already done."
            )
            return 1

    out("")
    out("TabQuest is ready.")
    out(f"TABQUEST_HOME = {dest}")
    out('Paste that path into the Patrol log setup panel and press "Save TABQUEST_HOME".')
    return 0


if __name__ == "__main__":
    if sys.version_info < (3, 10):
        print("This script needs Python 3.10 or later.")
        sys.exit(2)
    sys.exit(main(sys.argv[1:]))
