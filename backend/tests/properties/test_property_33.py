import re

from hypothesis import given, settings, strategies as st

from backend import routes

"""Property 33: Cleaned CLI text has no terminal controls and keeps plain text. Validates: 29.1, 29.2."""

_BAD = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\x1b]")
_plain_chars = st.characters(blacklist_categories=("Cs",), blacklist_characters="".join(chr(c) for c in list(range(0, 32)) + [127]) ) | st.sampled_from(["\n", "\t"])
_plain = st.text(alphabet=_plain_chars, max_size=60)
_sgr = st.builds(lambda ps: "\x1b[" + ";".join(str(p) for p in ps) + "m", st.lists(st.integers(0, 107), max_size=3))
_csi = st.builds(lambda p, f: f"\x1b[{p}{f}", st.from_regex(r"[0-9;?]{0,6}", fullmatch=True), st.sampled_from(list("ABCDHJKmhl")))
_osc = st.builds(lambda body, end: f"\x1b]{body}{end}", st.text(alphabet=st.characters(min_codepoint=32, max_codepoint=126), max_size=10), st.sampled_from(["\x07", "\x1b\\"]))
_escape = st.one_of(_sgr, _csi, _osc)


@settings(max_examples=200)
@given(st.text(max_size=80))
def test_no_terminal_controls_survive(text):
    assert not _BAD.search(routes.clean_cli_text(text))


@settings(max_examples=200)
@given(_plain)
def test_plain_text_is_kept(text):
    assert routes.clean_cli_text(text) == text


@settings(max_examples=200)
@given(_plain, st.data())
def test_escapes_between_characters_are_removed(text, data):
    pieces = []
    for ch in text:
        if data.draw(st.booleans()):
            pieces.append(data.draw(_escape))
        pieces.append(ch)
    pieces.append(data.draw(st.one_of(st.just(""), _escape)))
    assert routes.clean_cli_text("".join(pieces)) == text


def test_the_playwright_call_log_seen_live():
    seen = 'page.goto: net::ERR_UNSAFE_PORT at https://127.0.0.1:9/haunted-settings/\nCall log:\n\x1b[2m  - navigating to "https://127.0.0.1:9/haunted-settings/", waiting until "load"\x1b[22m'
    assert routes.clean_cli_text(seen) == 'page.goto: net::ERR_UNSAFE_PORT at https://127.0.0.1:9/haunted-settings/\nCall log:\n  - navigating to "https://127.0.0.1:9/haunted-settings/", waiting until "load"'
