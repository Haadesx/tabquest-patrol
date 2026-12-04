"""Stated versions and counts match the repository (spec patrol-readme Requirement 10, Property 11, issue #44)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend.tests import doc_counts as dc

ROOT = Path(__file__).resolve().parents[2]
SPECS = ROOT / ".kiro" / "specs"
VERSION = json.loads((ROOT / "app.json").read_text(encoding="utf-8"))["version"]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _spec_dirs() -> list[Path]:
    return sorted(p.parent for p in SPECS.glob("*/requirements.md"))


def repository_counts() -> dict[str, str]:
    dirs = _spec_dirs()
    designs = [d / "design.md" for d in dirs if (d / "design.md").is_file()]
    return {
        "specs": str(len(dirs)),
        "requirements": str(dc.count_requirements((d / "requirements.md").read_text(encoding="utf-8") for d in dirs)),
        "properties": str(dc.count_properties(p.read_text(encoding="utf-8") for p in designs)),
        "property_files": str(len(list((ROOT / "backend" / "tests" / "properties").glob("test_property_*.py")))),
        "log_rows": str(dc.count_log_rows(_read("docs/KIRO_LOG.md"))),
        "version_range": ".".join(VERSION.split(".")[:2]),
    }


# Requirement 10.1
def test_readme_current_version_is_app_json():
    found = re.findall(r"\(current version (\d+\.\d+\.\d+)\)", _read("README.md"))
    assert found == [VERSION], (found, VERSION)


# Requirements 10.2-10.4
def test_devpost_states_the_repository_counts():
    stated = dc.stated_counts(_read("docs/DEVPOST_CREW.md"))
    missing = [k for k, v in stated.items() if v is None]
    assert not missing, f"docs/DEVPOST_CREW.md no longer states: {missing}"
    actual = repository_counts()
    wrong = {k: (stated[k], actual[k]) for k in actual if stated[k] != actual[k]}
    assert not wrong, f"stated vs repository: {wrong}"


# Property 11 -----------------------------------------------------------------

_num = st.integers(min_value=1, max_value=120)
_title = st.text(alphabet="abcdefgh ", min_size=1, max_size=12).map(str.strip).filter(bool)


@st.composite
def _requirements_text(draw):
    """(text, number of requirement headings)."""
    lines, n = [], 0
    for _ in range(draw(st.integers(0, 12))):
        kind = draw(st.sampled_from(["heading", "prose", "deep", "indented", "plural", "property"]))
        k = draw(_num)
        if kind == "heading":
            lines.append(f"### Requirement {k}: {draw(_title)}")
            n += 1
        elif kind == "prose":
            lines.append(f"See Requirement {k}: it applies.")
        elif kind == "deep":
            lines.append(f"#### Requirement {k}: {draw(_title)}")
        elif kind == "indented":
            lines.append(f"    ### Requirement {k}: {draw(_title)}")
        elif kind == "plural":
            lines.append(f"### Requirements {k}: {draw(_title)}")
        else:
            lines.append(f"### Property {k}: {draw(_title)}")
    return "\n".join(lines), n


@st.composite
def _design_text(draw):
    """(text, number of distinct property numbers in headings)."""
    lines, seen = [], set()
    for _ in range(draw(st.integers(0, 12))):
        kind = draw(st.sampled_from(["h3", "h4", "prose", "h5", "indented", "requirement"]))
        k = draw(st.integers(1, 15))  # small range, so a number repeats
        if kind in ("h3", "h4"):
            lines.append(f"{'###' if kind == 'h3' else '####'} Property {k}: {draw(_title)}")
            seen.add(k)
        elif kind == "prose":
            lines.append(f"Validates Property {k}: the rule.")
        elif kind == "h5":
            lines.append(f"##### Property {k}: {draw(_title)}")
        elif kind == "indented":
            lines.append(f"  #### Property {k}: {draw(_title)}")
        else:
            lines.append(f"### Requirement {k}: {draw(_title)}")
    return "\n".join(lines), len(seen)


@settings(max_examples=200)
@given(st.lists(_requirements_text(), max_size=4), st.lists(_design_text(), max_size=4))
def test_property_11_counters_count_exactly_the_headings(reqs, designs):
    assert dc.count_requirements(t for t, _ in reqs) == sum(n for _, n in reqs)
    assert dc.count_properties(t for t, _ in designs) == sum(n for _, n in designs)


@settings(max_examples=200)
@given(
    st.lists(
        st.tuples(
            st.booleans(),
            st.dates().map(lambda d: d.isoformat()).filter(lambda s: re.fullmatch(r"\d{4}-\d{2}-\d{2}", s) is not None),
        ),
        max_size=10,
    )
)
def test_property_11_log_rows_are_the_dated_rows(rows):
    lines = ["# KIRO_LOG", "", "Corrected on 2026-12-03: rows were fixed.", "", "| time (ET) | what |", "| --- | --- |"]
    for dated, day in rows:
        lines.append(f"| {day} 10:00-10:05 | work |" if dated else f"| later, {day} | not a row |")
    assert dc.count_log_rows("\n".join(lines)) == sum(1 for dated, _ in rows if dated)


@settings(max_examples=200)
@given(_num, _num, _num, _num, _num, st.integers(0, 40), st.permutations(range(4)))
def test_property_11_stated_counts_reads_the_numbers(specs, reqs, props, files, rows, minor, order):
    parts = [
        f"- {specs} specs with {reqs} EARS requirements and {props} numbered correctness properties;",
        f"- {files} Hypothesis property test files at 200 examples each;",
        f"- {rows} rows in the Kiro session log, each with its commits;",
        f"Spec first for every version, 1.0 to 1.{minor}:",
    ]
    text = "\n".join(parts[i] for i in order)
    assert dc.stated_counts(text) == {
        "specs": str(specs),
        "requirements": str(reqs),
        "properties": str(props),
        "property_files": str(files),
        "log_rows": str(rows),
        "version_range": f"1.{minor}",
    }
    dropped = order[0]
    without = "\n".join(parts[i] for i in order if i != dropped)
    assert None in dc.stated_counts(without).values()
