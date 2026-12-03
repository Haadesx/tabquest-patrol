import json
import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend import mcp_server, routes, storage
from backend.tests import strategies as S

"""Property 26: A tool returns its route's answer. Validates: 23.5, 23.8."""


def _seed(store: dict) -> None:
    def replace(s):
        s.clear()
        s.update(store)

    storage.mutate_store(replace)


def _decode(result: dict) -> tuple[int, dict, bool]:
    (item,) = result["content"]
    assert item["type"] == "text"
    payload = json.loads(item["text"])
    status = payload.pop("status")
    return status, payload, result["isError"]


_target_choice = st.one_of(st.none(), st.sampled_from(["t-0", "t-1", "t-2"]), S.id_strings)


@st.composite
def calls(draw):
    tool = draw(st.sampled_from(["patrol_state", "patrol_targets", "patrol_report", "patrol_draft_fix"]))
    if tool == "patrol_report":
        tid = draw(_target_choice)
        return tool, ({} if tid is None else {"targetId": tid})
    if tool == "patrol_draft_fix":
        return tool, {"targetId": draw(S.id_strings | st.sampled_from(["t-0", "t-1"])),
                      "findingKey": draw(st.text(min_size=1, max_size=40))}
    return tool, {}


_DIRECT = {
    "patrol_state": lambda a: routes.state_read(),
    "patrol_targets": lambda a: routes.targets_list(),
    "patrol_report": lambda a: routes.report(a.get("targetId")),
    "patrol_draft_fix": lambda a: routes.draft_fix(dict(a)),
}


@settings(max_examples=200)
@given(S.stores(), calls())
def test_tool_result_equals_the_route_function(store, call):
    tool, args = call
    with tempfile.TemporaryDirectory() as d:
        storage.bind(Path(d) / "data")
        routes.reset_busy()
        try:
            _seed(store)
            direct = _DIRECT[tool](args)
            msg = {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": tool, "arguments": args}}
            reply = mcp_server.handle_message(msg)
        finally:
            storage.unbind()
    assert reply["id"] == 7 and "result" in reply
    status, body, is_error = _decode(reply["result"])
    assert status == direct.status
    assert body == json.loads(json.dumps(direct.body))
    assert is_error is (direct.status >= 400)
