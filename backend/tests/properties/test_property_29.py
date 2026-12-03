import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc, routes, storage
from backend.tests import strategies as S

"""Property 29: Queued notifications are the route's messages. Validates: 24.1."""

_urls = st.sampled_from(["https://example.com/", "http://localhost:8080/shop?x=1"])


@settings(max_examples=200)
@given(st.one_of(st.none(), S.usable_runs), S.notify_runs, _urls)
def test_queued_notifications_equal_the_route_messages(previous, run, url):
    with tempfile.TemporaryDirectory() as d:
        storage.bind(Path(d) / "data")
        try:
            summary = routes._notify_run({"targetId": "t-1", "url": url}, run, previous, routes.outbox_notifier())
            queued = [note for _rel, note in storage.outbox_entries()]
        finally:
            storage.unbind()
    plan = pc.plan_notifications(previous, run)
    expected = pc.notification_messages(url, run, plan)
    assert queued == [{"title": n["title"], "body": n["body"], "meta": n["meta"]} for n in expected]
    assert summary["delivered"] == 0
    assert summary["type"] == plan["type"]
    assert summary["alerts"] == len(plan["alerts"])
