from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 3: Truncation forces inconclusive. Validates: 9.5, 9.17, 12.6."""


@settings(max_examples=200)
@given(S.truncated_traces)
def test_truncated_is_inconclusive_never_trap(trace):
    r = pc.summarise(trace)
    assert r.ok
    assert r.value["status"] == "inconclusive"
    assert r.value["reason"] == "truncated"
    assert r.value["status"] not in ("trap", "blocked")

