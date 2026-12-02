from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 7: Diff order independence. Validates: 9.12, 9.13."""


@settings(max_examples=200)
@given(st.data())
def test_diff_ignores_finding_order(data):
    a = data.draw(S.finding_lists)
    b = data.draw(S.finding_lists)
    pa = data.draw(st.permutations(a))
    pb = data.draw(st.permutations(b))
    original = pc.diff_runs(S.run_from_findings(a), S.run_from_findings(b))
    shuffled = pc.diff_runs(S.run_from_findings(pa), S.run_from_findings(pb))
    assert original == shuffled

