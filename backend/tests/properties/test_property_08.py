from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 8: Diff determinism. Validates: 9.14."""


@settings(max_examples=200)
@given(S.finding_lists, S.finding_lists)
def test_diff_is_deterministic(a, b):
    ra, rb = S.run_from_findings(a), S.run_from_findings(b)
    assert pc.diff_runs(ra, rb) == pc.diff_runs(ra, rb)

