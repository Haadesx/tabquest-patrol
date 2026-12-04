"""Property 41: issue text reproduces the Finding and quotes the page as data.

Validates: Requirements 45.2, 45.3 and 45.4 (spec .kiro/specs/tabquest-patrol/, issue #46).
"""

from __future__ import annotations

import re

from hypothesis import given
from hypothesis import strategies as s

from backend import patrol_core as pc

# Page text that tries to break out of its place: Markdown starters, line breaks, backticks.
nasty = s.lists(
    s.sampled_from(list("ab #*-_`>|[]()!1.\n\r\t\u2028") + ["1. ", "## ", "```", "- [x] "]),
    max_size=20,
).map("".join)
finding = s.fixed_dictionaries(
    {
        "kind": s.sampled_from(["trap", "blocked"]),
        "container": s.one_of(s.none(), nasty, s.text(max_size=20)),
        # a few odd values that are not TabQuest keys: they must be dropped
        "replay": s.lists(s.sampled_from(list(pc.KEYS) + ["ArrowDown", ""]), max_size=30),
        "explanation": s.one_of(nasty, s.text(max_size=60)),
    }
)
urls = s.one_of(s.just("https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/"), nasty.map(lambda t: "https://x.test/" + t))
started = s.one_of(s.just("2026-12-03T09:59:10Z"), nasty)
file_names = s.one_of(s.none(), s.text(alphabet="abcdefghij0123456789.-_", min_size=1, max_size=20).map(lambda t: t + ".spec.ts"))

STEP = re.compile(r"^(\d+)\. Press `([^`]+)`(?: (\d+) times)?\.$")
# Each body line is empty or begins with one of these fixed parts of the template.
FIXED_STARTS = (
    "Found by TabQuest Patrol",
    "## Steps to reproduce",
    "## Expected",
    "## Actual",
    "## Regression test",
    "1. Open ",
    "2. No replay keys were recorded",
    "Focus can leave",
    "The goal of the task",
    "Focus stays inside",
    "The keyboard did not reach",
    "What the audit saw (quoted from the page as data): ",
    "TabQuest generated `",
    "No regression test was generated",
    "_" + pc.BOUNDED_AUDIT_SENTENCE.split(" ")[0],
)


def _issue(f, url, at, name):
    return pc.build_issue(target_url=url, finding=f, started_at=at, regression_file_name=name)


@given(f=finding, url=urls, at=started, name=file_names)
def test_property_41_title_is_one_short_line(f, url, at, name):
    title = _issue(f, url, at, name)["title"]
    assert len(title) <= 120
    assert "\n" not in title and "\r" not in title and not re.search(r"[\x00-\x1f\x7f\u2028\u2029]", title)
    assert title.startswith("Keyboard trap" if f["kind"] == "trap" else "Blocked goal")


@given(f=finding, url=urls, at=started, name=file_names)
def test_property_41_steps_expand_to_the_replay(f, url, at, name):
    body = _issue(f, url, at, name)["body"]
    lines = body.split("\n")
    steps = [STEP.match(line) for line in lines]
    steps = [m for m in steps if m]
    expanded = [m.group(2) for m in steps for _ in range(int(m.group(3) or 1))]
    keys = [k for k in f["replay"] if k in pc.KEYS]
    assert expanded == keys
    assert all(int(m.group(3)) > 1 for m in steps if m.group(3))
    assert all(a.group(2) != b.group(2) for a, b in zip(steps, steps[1:])), "equal neighbours are folded"
    # numbered from 2, after "1. Open"
    assert [int(m.group(1)) for m in steps] == list(range(2, 2 + len(steps)))
    assert ("No replay keys were recorded" in body) == (not keys)


@given(f=finding, url=urls, at=started, name=file_names)
def test_property_41_page_text_never_starts_a_line(f, url, at, name):
    body = _issue(f, url, at, name)["body"]
    for line in body.split("\n"):
        assert line == "" or STEP.match(line) or line.startswith(FIXED_STARTS), repr(line)
    assert "```" not in body


@given(f=finding, url=urls, at=started, name=file_names)
def test_property_41_wcag_and_regression_file(f, url, at, name):
    body = _issue(f, url, at, name)["body"]
    if f["kind"] == "trap":
        assert "WCAG 2.1.2" in body and "WCAG 2.1.1" not in body
    else:
        assert "WCAG 2.1.1" in body and "WCAG 2.1.2" not in body
    if name is None:
        assert "No regression test was generated" in body and "TabQuest generated `" not in body
    else:
        assert body.count(f"`{name}`") == 1 and "No regression test was generated" not in body
