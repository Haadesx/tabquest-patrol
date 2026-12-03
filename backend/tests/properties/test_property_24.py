from hypothesis import given, settings

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 24: Precedence is the specified literal (Requirement 9.4). Validates: 21.1, 21.2.

Property 1 derives its expected status from VERDICT_PRECEDENCE, so a reordered tuple passes it.
This test states the order as written in Requirement 9.4.
"""

SPEC_ORDER = ["trap", "blocked", "focus-lost", "completed", "intentional-loop"]


def test_precedence_constant_is_the_spec_order():
    assert list(pc.VERDICT_PRECEDENCE) == SPEC_ORDER


@settings(max_examples=200)
@given(S.complete_traces_with_findings)
def test_verdict_is_first_present_kind_in_spec_order(trace):
    present = {f["kind"] for f in trace["findings"]}
    expected = next(k for k in SPEC_ORDER if k in present)
    r = pc.summarise(trace)
    assert r.ok and r.value["status"] == expected
