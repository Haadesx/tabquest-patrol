from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 10: Diff symmetry. Validates: 9.16."""


def _keys(d, status):
    return {e["key"] for e in d["entries"] if e["status"] == status}


@settings(max_examples=200)
@given(S.finding_lists, S.finding_lists)
def test_new_of_ab_equals_fixed_of_ba(a, b):
    ra, rb = S.run_from_findings(a), S.run_from_findings(b)
    assert _keys(pc.diff_runs(ra, rb), "new") == _keys(pc.diff_runs(rb, ra), "fixed")

