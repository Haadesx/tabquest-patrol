from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 9: Diff identity. Validates: 9.15."""


@settings(max_examples=200)
@given(S.finding_lists)
def test_diff_with_self_has_no_new_or_fixed(fs):
    run = S.run_from_findings(fs)
    d = pc.diff_runs(run, run)
    assert not [e for e in d["entries"] if e["status"] in ("new", "fixed")]
    assert len(d["entries"]) == len(fs)

