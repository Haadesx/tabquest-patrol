from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 17: Generated target ids are charset-restricted. Validates: 11.4."""
import re


@settings(max_examples=200)
@given(st.text(max_size=40))
def test_generated_ids_are_safe(random_hex):
    tid = pc.generate_target_id(random_hex)
    assert re.fullmatch(r"[a-z0-9-]+", tid)

