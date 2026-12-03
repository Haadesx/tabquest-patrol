import json

from hypothesis import given, settings, strategies as st

from backend import mcp_server

"""Property 27: Out-of-schema arguments never reach a route. Validates: 23.6, 23.9."""

TOOLS = {t["name"]: t for t in mcp_server.TOOLS}
_non_strings = st.one_of(st.none(), st.booleans(), st.integers(), st.floats(allow_nan=False),
                         st.lists(st.integers(), max_size=2), st.dictionaries(st.text(max_size=3), st.integers(), max_size=2))


def _good_value(spec: dict) -> st.SearchStrategy:
    return st.text(max_size=min(spec["maxLength"], 20))


@st.composite
def bad_calls(draw):
    name = draw(st.sampled_from(sorted(TOOLS)))
    schema = TOOLS[name]["inputSchema"]
    props, required = schema["properties"], schema.get("required", [])
    args = {k: draw(_good_value(props[k])) for k in required}
    kinds = ["extra"]
    if required:
        kinds.append("missing")
    if props:
        kinds += ["non-string", "too-long"]
    kind = draw(st.sampled_from(kinds))
    if kind == "extra":
        key = draw(st.text(min_size=1, max_size=12).filter(lambda k: k not in props))
        args[key] = draw(st.one_of(st.text(max_size=5), _non_strings))
    elif kind == "missing":
        del args[draw(st.sampled_from(required))]
    elif kind == "non-string":
        args[draw(st.sampled_from(sorted(props)))] = draw(_non_strings)
    else:
        key = draw(st.sampled_from(sorted(props)))
        limit = props[key]["maxLength"]
        args[key] = "x" * (limit + draw(st.integers(1, 50)))
    return name, args, kind


@settings(max_examples=200)
@given(bad_calls())
def test_out_of_schema_arguments_never_reach_a_route(call):
    name, args, _kind = call
    calls: list[str] = []
    saved = dict(mcp_server.HANDLERS)
    for tool in saved:
        mcp_server.HANDLERS[tool] = lambda a, tool=tool: calls.append(tool)  # type: ignore[assignment]
    try:
        reply = mcp_server.handle_message(
            {"jsonrpc": "2.0", "id": "a", "method": "tools/call", "params": {"name": name, "arguments": args}}
        )
    finally:
        mcp_server.HANDLERS.clear()
        mcp_server.HANDLERS.update(saved)
    assert calls == []
    assert reply["id"] == "a"
    result = reply["result"]
    assert result["isError"] is True
    payload = json.loads(result["content"][0]["text"])
    assert payload["status"] == 400
    assert payload["error"]["code"] == "validation"


@settings(max_examples=200)
@given(st.sampled_from(sorted(TOOLS)), st.data())
def test_in_schema_arguments_reach_exactly_their_route(name, data):
    schema = TOOLS[name]["inputSchema"]
    props, required = schema["properties"], schema.get("required", [])
    args = {k: data.draw(_good_value(props[k])) for k in props if k in required or data.draw(st.booleans())}
    seen: list[tuple[str, dict]] = []
    saved = dict(mcp_server.HANDLERS)

    def spy(tool):
        from backend import routes

        def handler(a):
            seen.append((tool, a))
            return routes.ok({"ok": True})

        return handler

    for tool in saved:
        mcp_server.HANDLERS[tool] = spy(tool)
    try:
        reply = mcp_server.handle_message(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": args}}
        )
    finally:
        mcp_server.HANDLERS.clear()
        mcp_server.HANDLERS.update(saved)
    assert seen == [(name, args)]
    assert reply["result"]["isError"] is False
