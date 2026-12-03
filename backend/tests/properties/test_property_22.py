from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 22: Every trace the CLI can write is parsed. Validates: 19.1, 19.2, 19.5."""


@settings(max_examples=200)
@given(S.valid_traces)
def test_cli_exit_for_any_valid_trace_is_parsed(trace):
    assert pc.validate_trace(trace).ok
    code = pc.cli_exit_code_for(trace)
    assert pc.cli_exit_carries_trace(code)
    kinds = {f["kind"] for f in trace["findings"]}
    if kinds & {"trap", "blocked"}:
        assert code == 1
    elif trace["stats"]["truncated"]:
        assert code == 3
    else:
        assert code == 0


@settings(max_examples=200)
@given(S.truncated_traces.filter(lambda t: not {f["kind"] for f in t["findings"]} & {"trap", "blocked"}))
def test_exit_3_traces_summarise_inconclusive_never_error(trace):
    assert pc.cli_exit_code_for(trace) == 3
    r = pc.summarise(trace)
    assert r.ok and r.value["status"] == "inconclusive" and r.value["reason"] == "truncated"


@settings(max_examples=200)
@given(st.one_of(st.integers(min_value=-300, max_value=300), st.none(), st.booleans(), st.text(max_size=3)))
def test_only_0_1_3_carry_a_trace(code):
    expected = isinstance(code, int) and not isinstance(code, bool) and code in (0, 1, 3)
    assert pc.cli_exit_carries_trace(code) is expected
