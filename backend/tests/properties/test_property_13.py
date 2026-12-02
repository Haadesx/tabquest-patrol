from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 13: Task file round trip. Validates: 4.9, 9.2."""
import json


@settings(max_examples=200)
@given(S.task_files)
def test_task_file_round_trip(task):
    r = pc.validate_task_file(json.loads(json.dumps(task)))
    assert r.ok
    assert r.value == task


@settings(max_examples=200)
@given(st.text(min_size=1, max_size=pc.MAX_GOAL_TEXT), S.id_strings)
def test_generated_task_file_validates(goal, tid):
    g = pc.generate_task_file(tid, "https://example.com/", goal)
    assert g.ok
    assert pc.validate_task_file(json.loads(json.dumps(g.value))).value == g.value
    assert g.value["goal"] == {"type": "textVisible", "text": goal}
    assert g.value["keys"] == list(pc.KEYS)

