from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 5: Validators never throw and reject malformed input. Validates: 9.20, 8.8."""


@settings(max_examples=200)
@given(S.arbitrary_values)
def test_validators_never_raise(value):
    for fn in (pc.validate_store, pc.validate_trace, pc.validate_task_file, pc.summarise):
        r = fn(value)
        assert isinstance(r, pc.Validation)
        if not r.ok:
            assert r.field and r.message


@settings(max_examples=200)
@given(st.one_of(st.none(), st.booleans(), st.integers(), st.text(), st.lists(st.integers())))
def test_non_objects_are_rejected(value):
    for fn in (pc.validate_store, pc.validate_trace, pc.validate_task_file, pc.summarise):
        assert not fn(value).ok

