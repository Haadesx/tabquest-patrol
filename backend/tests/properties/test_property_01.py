from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 1: Verdict precedence among present finding kinds. Validates: 9.4, 9.19."""


@settings(max_examples=200)
@given(S.complete_traces_with_findings)
def test_verdict_is_highest_precedence_kind(trace):
    r = pc.summarise(trace)
    assert r.ok
    present = {f["kind"] for f in trace["findings"]}
    expected = next(k for k in pc.VERDICT_PRECEDENCE if k in present)
    assert r.value["status"] == expected
    if "completed" in present and present <= {"completed", "intentional-loop"}:
        assert r.value["status"] == "completed"

