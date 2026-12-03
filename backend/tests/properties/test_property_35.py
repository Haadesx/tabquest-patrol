from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc

"""Property 35: A Fix_Draft sentence never contains a placeholder. Validates: 36.1, 36.2, 36.3, 36.4, 36.5."""

PLACEHOLDERS = ("none recorded", "no named container")
FIELD_LINES = ("- Replay keys: ", "- Container: ")


def _clean(text: str) -> bool:
    low = text.lower()
    return not any(p in low for p in PLACEHOLDERS)


_text = st.text(max_size=40).filter(_clean)
_findings = st.fixed_dictionaries({
    "kind": st.sampled_from(list(pc.NOTIFY_KINDS)),
    "container": st.one_of(st.none(), _text),
    "replay": st.lists(st.sampled_from(list(pc.KEYS)), max_size=6),
    "explanation": _text,
})
_regression = st.one_of(
    st.tuples(st.just("codegen/t-1/x.spec.ts"), st.none()),
    st.tuples(st.none(), st.just("the TabQuest CLI is not built")),
)


def _draft(finding, presence, regression):
    test, problem = regression
    return pc.build_fix_draft(target_url="https://e.test/", finding=finding, close_control=presence,
                              regression_test=test, regression_problem=problem)


@settings(max_examples=200)
@given(_findings, st.sampled_from(list(pc.CLOSE_PRESENCE)), _regression)
def test_placeholders_only_as_field_values(finding, presence, regression):
    md = _draft(finding, presence, regression)
    lines = md.split("\n")
    for line in lines:
        if line.startswith(FIELD_LINES):
            continue
        assert not any(p in line.lower() for p in PLACEHOLDERS), line

    verify = lines[lines.index("## Verify") + 1:]
    bullets = [line for line in verify if line.startswith("- ")]
    assert bullets[0].startswith("- Replay the keys ") == bool(finding["replay"])
    if not finding["replay"]:
        assert "recorded no replay keys" in bullets[0]
        assert "Tab, Shift+Tab, Enter, Space and Escape" in bullets[0]
    has_container = finding["container"] is not None
    assert ("container" in "\n".join(verify).lower()) == has_container

    heading = lines[0]
    assert heading.startswith("# Draft fix: ")
    assert (" in \u201c" in heading) == has_container

    close = next(line for line in lines if line.startswith("- Close control: "))
    if not has_container:
        assert "in the container" not in close
        assert close == "- Close control: Not looked for: the finding has no container."
