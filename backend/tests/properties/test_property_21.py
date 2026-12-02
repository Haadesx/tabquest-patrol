from hypothesis import given, settings

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 21: A truncated run never alerts. Validates: 15.5, 15.6."""


@settings(max_examples=200)
@given(S.usable_runs, S.truncated_runs)
def test_truncated_run_never_alerts(previous, latest):
    plan = pc.plan_notifications(previous, latest)
    assert plan["alerts"] == []
    expected = "none" if pc.is_truncated(previous) else "inconclusive"
    assert plan["type"] == expected
    for note in pc.notification_messages("https://example.com/", latest, plan):
        assert note["meta"]["kind"] == "inconclusive"
        assert "inconclusive" in note["body"]
