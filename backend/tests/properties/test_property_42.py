"""Property 42: a Linkable_URL is written as an autolink of itself, anything else as before.

Validates: Requirements 16.14 and 45.7 (spec .kiro/specs/tabquest-patrol/, issue #48).
"""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from hypothesis import given
from hypothesis import strategies as s

from backend import patrol_core as pc

# The oracle is written from the glossary entry for Linkable_URL, not from Patrol code.
_CHAR_REF = re.compile(r"&(?:[A-Za-z][A-Za-z0-9]*|#[0-9]+|#[xX][0-9A-Fa-f]+);")


def linkable(u: str) -> bool:
    if len(u) > 200 or any(c in u for c in "<>`\\"):
        return False
    if _CHAR_REF.search(u):
        return False
    if re.search(r"[\s\x00-\x1f\x7f]", u):
        return False
    try:
        parts = urlsplit(u)
        return parts.scheme in ("http", "https") and bool(parts.hostname)
    except ValueError:
        return False


# CommonMark 0.31 autolink: < scheme : (no control, space, < or >)* >, scheme 2 to 32 characters.
AUTOLINK = re.compile(r"<[A-Za-z][A-Za-z0-9+.\-]{1,31}:[^\x00-\x20<>]*>")

tail_chars = list("ab_#()!~*[]{}|-.?=&;/:%`<>\\\"' \n\t") + ["&amp;", "&#38;", "&#x26;", "&nbsp", "é", "\u2028"]
tail = s.lists(s.sampled_from(tail_chars), max_size=40).map("".join)
schemes = s.sampled_from(["https://", "http://", "HTTPS://", "ftp://", "javascript:", "", "https:///"])
hosts = s.sampled_from(["x.test", "haadesx.github.io", "localhost:4173", "", "a_b.test"])
urls = s.one_of(
    s.builds(lambda a, b, c: a + b + "/" + c, schemes, hosts, tail),
    s.just("https://haadesx.github.io/Kiroween26/fixtures/cursed-checkout/"),
    s.just("https://x.test/" + "a" * 190),
    s.just("https://x.test/" + "a" * 186),
    s.text(max_size=60),
)
finding = s.fixed_dictionaries(
    {
        "kind": s.sampled_from(["trap", "blocked"]),
        "container": s.one_of(s.none(), s.text(max_size=10)),
        "replay": s.lists(s.sampled_from(list(pc.KEYS)), max_size=5),
        "explanation": s.text(max_size=20),
    }
)


@given(u=urls)
def test_property_42_md_url_is_an_autolink_exactly_for_a_linkable_url(u):
    out = pc.md_url(u)
    assert "\n" not in out and "\r" not in out
    if linkable(u):
        assert out == "<" + u + ">"
        assert AUTOLINK.fullmatch(out), out
    else:
        assert out == pc.md_text(u, 200)


@given(u=urls, f=finding)
def test_property_42_issue_and_draft_use_md_url(u, f):
    body = pc.build_issue(target_url=u, finding=f, started_at="2026-12-04T04:00:00Z", regression_file_name=None)["body"]
    assert "\n1. Open " + pc.md_url(u) + ".\n" in body
    draft = pc.build_fix_draft(target_url=u, finding=f, close_control="absent", regression_test=None)
    assert "\n- Target: " + pc.md_url(u) + "\n" in draft
