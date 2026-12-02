from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 12: Verdict order independence. Validates: 9.18."""


@settings(max_examples=200)
@given(st.data())
def test_verdict_status_ignores_finding_order(data):
    trace = data.draw(S.valid_traces)
    shuffled = dict(trace, findings=data.draw(st.permutations(trace["findings"])))
    a, b = pc.summarise(trace), pc.summarise(shuffled)
    assert a.ok and b.ok
    assert a.value["status"] == b.value["status"]

