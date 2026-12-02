from hypothesis import given, settings

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 19: Alert set equals new trap and blocked findings. Validates: 15.3, 15.4."""


@settings(max_examples=200)
@given(S.usable_runs, S.complete_runs)
def test_alert_set_is_exactly_new_trap_and_blocked(previous, latest):
    plan = pc.plan_notifications(previous, latest)
    diff = pc.diff_runs(previous, latest)
    expected = {
        e["key"] for e in diff["entries"]
        if e["status"] == "new" and e["finding"]["kind"] in ("trap", "blocked")
    }
    keys = [a["key"] for a in plan["alerts"]]
    assert len(keys) == len(set(keys))
    assert set(keys) == expected
    assert all(a["kind"] in ("trap", "blocked") for a in plan["alerts"])
    assert plan["type"] == ("regression" if expected else "none")
    notes = pc.notification_messages("https://example.com/", latest, plan)
    assert [n["meta"]["findingKey"] for n in notes] == keys
