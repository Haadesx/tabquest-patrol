from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 14: Store round trip. Validates: 8.11."""
import json


@settings(max_examples=200)
@given(S.stores())
def test_store_round_trip(store):
    r = pc.validate_store(json.loads(json.dumps(store)))
    assert r.ok, (r.field, r.message)
    assert r.value == store

