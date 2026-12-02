from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 16: URL validator accepts only http/https. Validates: 4.8, 11.1."""

_schemes = st.sampled_from(
    ["http", "https", "HTTP", "HtTpS", "ftp", "file", "javascript", "data", "ws", "gopher", "mailto"]
)
_hosts = st.from_regex(r"[a-z][a-z0-9]{0,10}(\.[a-z]{2,4})?", fullmatch=True)
_paths = st.from_regex(r"(/[a-zA-Z0-9_.-]{0,8}){0,3}", fullmatch=True)


@settings(max_examples=200)
@given(_schemes, _hosts, _paths)
def test_accepts_iff_http_or_https(scheme, host, path):
    url = f"{scheme}://{host}{path}"
    assert pc.is_http_url(url) == (scheme.lower() in ("http", "https"))


@settings(max_examples=200)
@given(st.text(max_size=40))
def test_arbitrary_text_accepted_only_with_http_scheme(s):
    if pc.is_http_url(s):
        assert s.lower().startswith(("http://", "https://"))

