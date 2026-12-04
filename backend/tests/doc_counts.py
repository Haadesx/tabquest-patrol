"""Counting helpers for the stated-numbers doc tests (spec patrol-readme Requirement 10, issue #44).

Pure functions over text, so the counting rules are tested apart from the files (Property 11).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

REQUIREMENT_HEADING = re.compile(r"^### Requirement (\d+):", re.M)
PROPERTY_HEADING = re.compile(r"^#{3,4} Property (\d+):", re.M)
DATED_ROW = re.compile(r"^\| \d{4}-\d{2}-\d{2}\b", re.M)

# The Devpost sentences each count is read from (docs/DEVPOST_CREW.md, "How Kiro built it").
STATED = {
    "specs": re.compile(r"\b(\d+) specs with \d+ EARS requirements\b"),
    "requirements": re.compile(r"\b(\d+) EARS requirements\b"),
    "properties": re.compile(r"\b(\d+) numbered correctness properties\b"),
    "property_files": re.compile(r"\b(\d+) Hypothesis property test files\b"),
    "log_rows": re.compile(r"\b(\d+) rows in the Kiro session log\b"),
    "version_range": re.compile(r"\b1\.0 to (\d+\.\d+)\b"),
}


def count_requirements(texts: Iterable[str]) -> int:
    """Lines ``### Requirement N:`` over all requirements texts."""
    return sum(len(REQUIREMENT_HEADING.findall(t)) for t in texts)


def count_properties(texts: Iterable[str]) -> int:
    """Distinct N of ``### Property N:`` or ``#### Property N:`` per design text, summed."""
    return sum(len({int(n) for n in PROPERTY_HEADING.findall(t)}) for t in texts)


def count_log_rows(text: str) -> int:
    """Table rows whose first cell begins with a date ``YYYY-MM-DD``."""
    return len(DATED_ROW.findall(text))


def stated_counts(text: str) -> dict[str, str | None]:
    """The number each Devpost statement gives, or ``None`` when the statement is missing."""
    out: dict[str, str | None] = {}
    for name, pattern in STATED.items():
        m = pattern.search(text)
        out[name] = m.group(1) if m else None
    return out
