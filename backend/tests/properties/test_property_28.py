import io
import json

from hypothesis import given, settings, strategies as st

from backend import mcp_server

"""Property 28: One answer per request, and the server keeps serving. Validates: 23.2, 23.3, 23.7."""

_ids = st.one_of(st.integers(-10**6, 10**6), st.text(max_size=8))
_no_newline = st.text(alphabet=st.characters(blacklist_characters="\r\n\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"), max_size=20)


def _line(obj) -> str:
    return json.dumps(obj)


@st.composite
def entries(draw):
    """A line and the id its one reply must carry, or ``None`` for no reply."""
    kind = draw(st.sampled_from(["request", "notification", "bad-json", "non-object", "no-jsonrpc", "bad-id", "unknown-tool", "bad-args", "blank"]))
    if kind == "request":
        rid = draw(_ids)
        method = draw(st.sampled_from(["initialize", "ping", "tools/list", "resources/list", "x/unknown"]))
        return _line({"jsonrpc": "2.0", "id": rid, "method": method}), ("reply", rid)
    if kind == "notification":
        return _line({"jsonrpc": "2.0", "method": draw(st.sampled_from(["notifications/initialized", "tools/call", "x"]))}), ("none", None)
    if kind == "bad-json":
        text = draw(_no_newline.map(lambda s: "{" + s))

        def broken(s):
            try:
                json.loads(s)
            except ValueError:
                return True
            return False

        if not broken(text):
            text = "{" + text
        return text, ("reply", None)
    if kind == "non-object":
        value = draw(st.one_of(st.integers(), st.text(max_size=5), st.lists(st.integers(), max_size=3), st.none(), st.booleans()))
        return _line(value), ("reply", None)
    if kind == "no-jsonrpc":
        rid = draw(_ids)
        return _line({"id": rid, "method": "ping"}), ("reply", rid)
    if kind == "bad-id":
        return _line({"jsonrpc": "2.0", "id": draw(st.one_of(st.floats(allow_nan=False), st.booleans(), st.lists(st.integers(), max_size=2))), "method": "ping"}), ("reply", None)
    if kind == "unknown-tool":
        rid = draw(_ids)
        name = draw(st.text(max_size=10).filter(lambda n: n not in {t["name"] for t in mcp_server.TOOLS}))
        return _line({"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": name}}), ("reply", rid)
    if kind == "bad-args":
        rid = draw(_ids)
        return _line({"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": "patrol_run", "arguments": {"targetId": 5}}}), ("reply", rid)
    return draw(st.sampled_from(["", "   ", "\t"])), ("none", None)


@settings(max_examples=200)
@given(st.lists(entries(), max_size=12))
def test_one_reply_per_request_in_order(items):
    stdin = io.StringIO("".join(line + "\n" for line, _ in items))
    stdout = io.StringIO()
    mcp_server.serve(stdin, stdout)
    out = stdout.getvalue().splitlines()
    expected = [rid for _, (what, rid) in items if what == "reply"]
    assert len(out) == len(expected)
    for text, rid in zip(out, expected):
        reply = json.loads(text)
        assert reply["jsonrpc"] == "2.0"
        assert reply["id"] == rid
        assert ("result" in reply) != ("error" in reply)
