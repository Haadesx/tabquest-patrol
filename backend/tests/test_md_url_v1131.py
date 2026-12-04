"""v1.13.1: the Target URL is a working Markdown link (Requirements 16.14 and 45.7, issue #48)."""

from __future__ import annotations

from backend import patrol_core as pc

# The URL from issue #48: GitHub rendered the md_text form as href ".../cursed%5C_checkout/...".
BROKEN_BEFORE = "https://haadesx.github.io/Kiroween26/fixtures/cursed_checkout/index.html?task=pay_now#step_2"
FINDING = {"kind": "trap", "container": "Cookie (required)", "replay": ["Tab", "Escape"], "explanation": "x_y"}


def test_issue_body_opens_the_url_as_an_autolink():
    body = pc.build_issue(target_url=BROKEN_BEFORE, finding=FINDING, started_at="t", regression_file_name=None)["body"]
    assert f"\n1. Open <{BROKEN_BEFORE}>.\n" in body
    assert "\\_" not in body.split("\n1. Open ", 1)[1].split("\n", 1)[0]


def test_fix_draft_target_line_is_an_autolink():
    draft = pc.build_fix_draft(target_url=BROKEN_BEFORE, finding=FINDING, close_control="absent", regression_test=None)
    assert f"\n- Target: <{BROKEN_BEFORE}>\n" in draft


def test_page_text_is_still_escaped():
    body = pc.build_issue(target_url=BROKEN_BEFORE, finding=FINDING, started_at="t", regression_file_name=None)["body"]
    assert "\u201cCookie \\(required\\)\u201d" in body
    assert "data): x\\_y" in body


def test_fallbacks_keep_md_text():
    for u in (
        "https://x.test/a b",  # space
        "https://x.test/<b>",  # angle brackets end an autolink
        "https://x.test/`x`",  # backtick
        "https://x.test/a\\b",  # backslash: renderers encode it, browsers turn it into /
        "https://x.test/?a=1&amp;b=2",  # a character reference is decoded by the renderer
        "https://x.test/?a=1&#38;b=2",
        "javascript:alert(1)",
        "https://x.test/" + "a" * 186,  # 201 characters
        "not a url",
    ):
        assert pc.md_url(u) == pc.md_text(u, 200), u


def test_edges_that_stay_linkable():
    for u in (
        "https://x.test/" + "a" * 185,  # exactly 200 characters
        "https://x.test/?a=1&b=2&c",  # a bare & is not a character reference
        "https://x.test/&amp",  # no semicolon: not a reference
        "http://localhost:4173/?fixed=1",
        "https://x.test/p(1)!~*[x]",
    ):
        assert len(u) <= 200
        assert pc.md_url(u) == f"<{u}>", u
