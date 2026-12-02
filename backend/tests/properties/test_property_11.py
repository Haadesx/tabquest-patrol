from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 11: No previous run yields an all-new baseline. Validates: 9.12, 4.33."""


@settings(max_examples=200)
@given(S.finding_lists)
def test_no_previous_run_is_all_new_baseline(fs):
    d = pc.diff_runs(None, S.run_from_findings(fs))
    assert d["baseline"] is True
    assert d["hasPreviousRun"] is False
    assert len(d["entries"]) == len(fs)
    assert all(e["status"] == "new" for e in d["entries"])

