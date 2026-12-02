from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 15: Store retention keeps the newest runs. Validates: 8.5."""


@settings(max_examples=200)
@given(st.lists(st.integers(), max_size=60))
def test_retention_keeps_newest_twenty(runs):
    kept, dropped = pc.apply_retention(runs)
    assert kept == runs[-20:]
    assert kept + dropped == runs[len(dropped):] + dropped or dropped + kept == runs
    assert dropped + kept == runs
    assert len(kept) <= 20

