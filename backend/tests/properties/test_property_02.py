from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 2: Empty findings summarise as inconclusive. Validates: 9.6."""


@settings(max_examples=200)
@given(S.complete_traces_no_findings)
def test_empty_findings_inconclusive(trace):
    r = pc.summarise(trace)
    assert r.ok
    assert r.value["status"] == "inconclusive"
    assert r.value["reason"] == "no-findings"

