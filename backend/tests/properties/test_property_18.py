from hypothesis import given, settings

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 18: Baseline runs never notify. Validates: 15.2."""


@settings(max_examples=200)
@given(S.notify_runs)
def test_baseline_run_never_notifies(run):
    plan = pc.plan_notifications(None, run)
    assert plan == {"type": "none", "alerts": []}
    assert pc.notification_messages("https://example.com/", run, plan) == []
