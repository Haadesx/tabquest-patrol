from hypothesis import given, settings, strategies as st

from backend import mcp_server, patrol_core as pc, routes
from backend.tests import strategies as S

"""Property 29: Pending notifications are the route's messages. Validates: 24.1."""

_urls = st.sampled_from(["https://example.com/", "http://localhost:8080/shop?x=1"])


@settings(max_examples=200)
@given(st.one_of(st.none(), S.usable_runs), S.notify_runs, _urls)
def test_pending_notifications_equal_the_route_messages(previous, run, url):
    sink: list[dict] = []
    target = {"targetId": "t-1", "url": url}
    summary = routes._notify_run(target, run, previous, mcp_server.collecting_notifier(sink))
    plan = pc.plan_notifications(previous, run)
    expected = pc.notification_messages(url, run, plan)
    assert [(p["title"], p["body"]) for p in sink] == [(n["title"], n["body"]) for n in expected]
    assert summary["delivered"] == 0
    assert summary["type"] == plan["type"]
    assert summary["alerts"] == len(plan["alerts"])
