"""KIRO_LOG times agree with git (spec patrol-readme, Requirement 9, Property 10; review of #35).

The rows for #30, #32 and #34 were once written from memory: the #34 row said 20:10-20:35 ET
while its commits were made 19:25-19:30 and the row itself was written before 20:10. These
tests read the commits' author times and the commit that last wrote each row (git blame).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hypothesis import given, settings, strategies as st

ROOT = Path(__file__).resolve().parents[2]
LOG = "docs/KIRO_LOG.md"

# Every row is in December 2026, when New York is on EST (UTC-5). EST_FROM/EST_TO bound the
# period so a row outside it cannot be checked against the wrong offset (design, KIRO_LOG times).
ET = timezone(timedelta(hours=-5))
EST_FROM = datetime(2026, 11, 1, 2, 0, tzinfo=ET)
EST_TO = datetime(2027, 3, 14, 2, 0, tzinfo=ET)

TIME_CELL = re.compile(
    r"^(?P<date>\d{4}-\d{2}-\d{2}) (?P<start>\d{2}:\d{2})(?:[-\u2013](?P<end>\d{2}:\d{2}))?"
    r"(?: \((?P<label>commit times?)\))?$"
)
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")


@dataclass(frozen=True)
class Row:
    line: int  # 1-based line number in docs/KIRO_LOG.md
    time_cell: str
    start: int  # minutes since the epoch
    end: int
    label: bool  # "(commit times)" or "(commit time)"
    shas: tuple[str, ...]


def row_problems(start: int, end: int, label: bool, commit_times: list[int], written_at: int) -> list[str]:
    """The rules of Requirement 9.3-9.5 that a row breaks; all values are whole minutes."""
    problems = []
    if end < start:
        problems.append("end is before start")
    if any(c < start for c in commit_times):
        problems.append("a listed commit is before the start")
    if label and (start != min(commit_times) or end != max(commit_times)):
        problems.append("labelled commit times but does not span exactly the listed commits")
    if end > written_at:
        problems.append("end is later than the commit that wrote the row")
    return problems


def _minute(dt: datetime) -> int:
    return int(dt.timestamp()) // 60


def _git(*args: str) -> str:
    done = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, f"git {' '.join(args)} failed: {done.stderr.strip()}"
    return done.stdout


def parse_rows(text: str) -> list[Row]:
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not re.match(r"^\| \d{4}-", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        m = TIME_CELL.match(cells[0])
        assert m, f"{LOG}:{number}: time cell {cells[0]!r} is not 'YYYY-MM-DD HH:MM[-HH:MM][ (commit times)]'"
        day = datetime.strptime(m["date"], "%Y-%m-%d").replace(tzinfo=ET)

        def at(hhmm: str) -> datetime:
            h, mi = (int(x) for x in hhmm.split(":"))
            return day.replace(hour=h, minute=mi)

        start = at(m["start"])
        end = at(m["end"]) if m["end"] else start
        assert EST_FROM <= start and end < EST_TO, f"{LOG}:{number}: {cells[0]} is outside the EST period the test assumes"
        shas = tuple(SHA.findall(cells[-1]))
        assert shas, f"{LOG}:{number}: no commit listed"
        rows.append(Row(number, cells[0], _minute(start), _minute(end), bool(m["label"]), shas))
    return rows


def _author_minute(sha: str) -> int:
    # Requirement 9.6: a commit missing from the history fails; it is never skipped.
    done = subprocess.run(
        ["git", "-C", str(ROOT), "log", "-1", "--format=%at", sha], capture_output=True, text=True, encoding="utf-8"
    )
    assert done.returncode == 0 and done.stdout.strip(), (
        f"commit {sha} listed in {LOG} is not in the checked-out history (CI must fetch it all): {done.stderr.strip()}"
    )
    return int(done.stdout.strip()) // 60


def _written_minutes() -> dict[int, int]:
    """Final line number -> author time (minutes) of the commit that last wrote it."""
    out = _git("blame", "--line-porcelain", "--", LOG)
    written: dict[int, int] = {}
    line_no = 0
    for raw in out.splitlines():
        header = re.match(r"^[0-9a-f]{40} \d+ (\d+)", raw)
        if header:
            line_no = int(header.group(1))
        elif raw.startswith("author-time "):
            written[line_no] = int(raw.split()[1]) // 60
    return written


def _fmt(minute: int) -> str:
    return datetime.fromtimestamp(minute * 60, ET).strftime("%m-%d %H:%M")


def test_every_row_agrees_with_git():
    rows = parse_rows((ROOT / LOG).read_text(encoding="utf-8"))
    assert rows, "no rows found"
    written = _written_minutes()
    failures = []
    for row in rows:
        commits = [_author_minute(s) for s in row.shas]
        for problem in row_problems(row.start, row.end, row.label, commits, written[row.line]):
            failures.append(
                f"{LOG}:{row.line} [{row.time_cell}]: {problem} (commits {', '.join(_fmt(c) for c in commits)} ET; "
                f"row written {_fmt(written[row.line])} ET)"
            )
    assert not failures, "\n".join(failures)


def test_log_says_which_rows_were_corrected():
    head = (ROOT / LOG).read_text(encoding="utf-8").split("\n| ", 1)[0]
    assert re.search(r"[Cc]orrected after review", head), "KIRO_LOG has no correction line under its header (Requirement 9.7)"


def test_a_commit_missing_from_the_history_fails():
    # Requirement 9.6: never a skip, never a silent pass.
    try:
        _author_minute("0000000")
    except AssertionError as error:
        assert "not in the checked-out history" in str(error)
    else:
        raise AssertionError("a missing commit was accepted")


def test_parse_reads_both_dash_forms_and_labels():
    text = (
        "| 2026-12-02 02:15\u201302:27 | s | w | a | 9b72148 |\n"
        "| 2026-12-03 19:25-19:30 (commit times) | s | w | a | 37a9d1c, 0058ed4 |\n"
        "| 2026-12-03 00:12 (commit time) | s | w | a | 0fb5973 |\n"
    )
    a, b, c = parse_rows(text)
    assert (a.end - a.start, a.label) == (12, False)
    assert (b.end - b.start, b.label, b.shas) == (5, True, ("37a9d1c", "0058ed4"))
    assert (c.end, c.label) == (c.start, True)


# Property 10 -------------------------------------------------------------------------------

_minutes = st.integers(min_value=0, max_value=5000)


@settings(max_examples=200)
@given(
    start=_minutes,
    end=_minutes,
    label=st.booleans(),
    commits=st.lists(_minutes, min_size=1, max_size=6),
    written=_minutes,
)
def test_property_10_any_row(start, end, label, commits, written):
    honest = (
        end >= start
        and all(c >= start for c in commits)
        and end <= written
        and (not label or (start == min(commits) and end == max(commits)))
    )
    assert (row_problems(start, end, label, commits, written) == []) == honest


@settings(max_examples=200)
@given(
    start=_minutes,
    span=st.integers(min_value=0, max_value=300),
    inner=st.lists(st.integers(min_value=0, max_value=300), max_size=4),
    slack=st.integers(min_value=0, max_value=300),
    label=st.booleans(),
    fault=st.sampled_from(["none", "commit-early", "future", "label-wide", "label-narrow", "reversed"]),
    by=st.integers(min_value=1, max_value=120),
)
def test_property_10_honest_rows_pass_and_each_fault_fails(start, span, inner, slack, label, fault, by):
    end = start + span
    commits = [start, end] + [start + min(i, span) for i in inner]
    written = end + slack
    if fault == "commit-early":
        commits.append(start - by)
    elif fault == "future":
        written = end - by
    elif fault == "label-wide":
        label, end, written = True, end + by, written + by
    elif fault == "label-narrow":
        label, commits = True, commits + [end + by]
    elif fault == "reversed":
        end, commits, written = start - by, [start], max(written, start)
    problems = row_problems(start, end, label, commits, written)
    assert (problems == []) == (fault == "none"), (fault, problems)
