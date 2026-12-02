from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 20: An unchanged rerun is idempotent. Validates: 15.6, 15.8."""


@settings(max_examples=200)
@given(S.finding_lists, st.booleans(), st.randoms(use_true_random=False))
def test_unchanged_rerun_never_notifies(fs, truncated, rnd):
    previous = S.usable_run_from_findings(fs, truncated, run_id="r-a")
    shuffled = list(fs)
    rnd.shuffle(shuffled)
    rerun = S.usable_run_from_findings(shuffled, truncated, run_id="r-b")
    plan = pc.plan_notifications(previous, rerun)
    assert plan == {"type": "none", "alerts": []}
    assert pc.plan_notifications(previous, rerun) == plan


@settings(max_examples=200)
@given(S.usable_runs, S.usable_runs)
def test_planning_is_deterministic(previous, latest):
    assert pc.plan_notifications(previous, latest) == pc.plan_notifications(previous, latest)
