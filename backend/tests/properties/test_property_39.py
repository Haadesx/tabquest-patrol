"""Property 39: the Verify steps name the file and the command.

Validates: Requirement 43.1 (spec .kiro/specs/tabquest-patrol/, issue #36).
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as s

from backend import patrol_core as pc

COMMAND = "pnpm exec playwright test tests/generated"

file_name = s.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789.-_", min_size=1, max_size=30).map(
    lambda t: t + ".spec.ts"
)
finding = s.fixed_dictionaries(
    {
        "kind": s.sampled_from(["trap", "blocked"]),
        "container": s.one_of(s.none(), s.text(min_size=1, max_size=20)),
        "replay": s.lists(s.sampled_from(list(pc.KEYS)), max_size=4),
        "explanation": s.text(max_size=40),
    }
)


def _verify(markdown: str) -> str:
    return markdown.split("## Verify", 1)[1]


@given(finding=finding, name=file_name, target=s.sampled_from(["t-1a2b3c", "t-ffffff"]))
def test_property_39_verify_names_file_and_command(finding, name, target):
    md = pc.build_fix_draft(
        target_url="https://x.test/",
        finding=finding,
        close_control="absent",
        regression_test=f"codegen/{target}/{name}",
    )
    verify = _verify(md)
    assert verify.count(f"tests/generated/{name}") == 1, verify
    assert verify.count(COMMAND) == 1, verify
    assert "TABQUEST_TASK_URL" in verify


@given(finding=finding, problem=s.one_of(s.none(), s.text(min_size=1, max_size=30)))
def test_property_39_no_test_no_steps(finding, problem):
    md = pc.build_fix_draft(
        target_url="https://x.test/",
        finding=finding,
        close_control="absent",
        regression_test=None,
        regression_problem=problem,
    )
    verify = _verify(md)
    assert "tests/generated/" not in verify and COMMAND not in verify and "TABQUEST_TASK_URL" not in verify
