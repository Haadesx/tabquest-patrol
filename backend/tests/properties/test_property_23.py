import re

from hypothesis import assume, given, settings, strategies as st

from backend import patrol_core as pc

"""Property 23: Task labels are clean, bounded and faithful. Validates: 20.2, 20.3, 20.4, 20.6."""

_BAD = re.compile(r"[\x00-\x1f\x7f\u2028\u2029]")
_kinds = st.sampled_from(["provided", "generated", "other", ""])
_any_text = st.one_of(st.none(), st.text(max_size=200), st.text(min_size=81, max_size=300), st.integers())

# Clean: no control characters or separators, no leading/trailing or doubled whitespace.
_clean = st.from_regex(r"[A-Za-z0-9_\-][A-Za-z0-9_\- .()]{0,78}[A-Za-z0-9_\-)]?", fullmatch=True).filter(
    lambda s: "  " not in s and s == s.strip()
)
_suffix = st.sampled_from([".task.json", ".json", ".TASK.JSON", ".Json"])


def _no_inner_suffix(stem: str) -> bool:
    return re.search(r"(\.task|\.json)$", stem, re.I) is None


@settings(max_examples=200)
@given(_kinds, _any_text, _any_text)
def test_label_is_one_clean_bounded_line(kind, name, goal):
    label = pc.task_label(kind, name, goal)
    assert isinstance(label, str) and label
    assert len(label) <= pc.TASK_LABEL_MAX
    assert not _BAD.search(label)
    assert label == label.strip()


@settings(max_examples=200)
@given(_clean, _clean, _suffix, _suffix)
def test_provided_label_is_the_stem_and_distinct_stems_differ(a, b, sa, sb):
    assume(_no_inner_suffix(a) and _no_inner_suffix(b))
    la = pc.task_label("provided", a + sa)
    lb = pc.task_label("provided", b + sb)
    assert la == a and lb == b
    if a != b:
        assert la != lb


@settings(max_examples=200)
@given(_clean)
def test_generated_label_is_the_goal_text(goal):
    assert pc.task_label("generated", "t-abc.json", goal) == goal


@settings(max_examples=200)
@given(st.text(max_size=300))
def test_generated_label_is_the_cleaned_goal_or_the_fallback(goal):
    label = pc.task_label("generated", "t-abc.json", goal)
    cleaned = pc.plain_line(goal, pc.TASK_LABEL_MAX)
    assert label == (cleaned or "goal task")


@settings(max_examples=200)
@given(st.text(alphabet="abc-_", min_size=81, max_size=300), _suffix)
def test_long_provided_names_are_clipped(stem, suffix):
    label = pc.task_label("provided", stem + suffix)
    assert len(label) == pc.TASK_LABEL_MAX and label.endswith("\u2026")


def test_pre_v12_generated_target_and_edge_names():
    assert pc.task_label("generated", "t-abc.json", None) == "goal task"
    assert pc.task_label("provided", ".task.json") == ".task.json"
    assert pc.task_label("provided", "") == "task"
    assert pc.task_label("provided", "cursed-checkout.task.json") == "cursed-checkout"
