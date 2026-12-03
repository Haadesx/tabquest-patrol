"""v1.1 unit tests for the pure notification and draft-fix logic."""

from __future__ import annotations

import json
import re
from pathlib import Path

from backend import patrol_core as pc
from backend.tests.strategies import usable_run_from_findings

EVIDENCE = Path(__file__).resolve().parents[2] / "docs" / "evidence"

TRAP = {"kind": "trap", "container": "Join the Coven", "replay": ["Shift+Tab", "Enter"],
        "explanation": "focus cycles and no key leaves"}
BLOCKED = {"kind": "blocked", "container": None, "replay": [], "explanation": "goal never reached"}
LOOP = {"kind": "intentional-loop", "container": "Settings", "replay": ["Tab"], "explanation": "modal"}
LOST = {"kind": "focus-lost", "container": None, "replay": ["Enter"], "explanation": "body"}
DONE = {"kind": "completed", "container": None, "replay": ["Tab"], "explanation": "goal"}


def run(fs, truncated=False, rid="r-1"):
    return usable_run_from_findings(fs, truncated, run_id=rid)


# ---- previous_usable --------------------------------------------------------


def test_previous_usable_skips_error_and_not_run():
    good = run([TRAP], rid="r-good")
    err = {**run([], rid="r-err"), "verdict": pc.error_verdict("timeout", "x")}
    assert pc.previous_usable([good, err, {"verdict": pc.not_run_verdict()}]) is good
    assert pc.previous_usable([err]) is None
    assert pc.previous_usable([]) is None
    assert pc.previous_usable("nope") is None


# ---- plan_notifications ------------------------------------------------------


def test_regression_alerts_only_new_trap_and_blocked():
    prev = run([DONE])
    latest = run([DONE, TRAP, BLOCKED, LOOP, LOST], rid="r-2")
    plan = pc.plan_notifications(prev, latest)
    assert plan["type"] == "regression"
    assert sorted(a["kind"] for a in plan["alerts"]) == ["blocked", "trap"]


def test_unchanged_trap_does_not_alert_again():
    assert pc.plan_notifications(run([TRAP]), run([TRAP], rid="r-2")) == {"type": "none", "alerts": []}


def test_error_latest_and_unusable_previous():
    err = {**run([TRAP]), "verdict": pc.error_verdict("exit-code", "boom", 2)}
    assert pc.plan_notifications(run([DONE]), err)["type"] == "none"
    # an unusable previous is no previous: a baseline, silent
    assert pc.plan_notifications(err, run([TRAP], rid="r-2"))["type"] == "none"


def test_truncated_latest_is_inconclusive_notice_without_alerts():
    plan = pc.plan_notifications(run([DONE]), run([TRAP], truncated=True, rid="r-2"))
    assert plan == {"type": "inconclusive", "alerts": []}
    assert pc.plan_notifications(run([TRAP], truncated=True), run([TRAP], truncated=True, rid="r-2"))["type"] == "none"
    assert pc.plan_notifications(None, run([TRAP], truncated=True))["type"] == "none"


# ---- notification_messages ---------------------------------------------------


def test_alert_message_names_url_kind_container_explanation_and_keys():
    latest = run([TRAP], rid="r-2")
    plan = pc.plan_notifications(run([]), latest)
    (note,) = pc.notification_messages("https://example.com/shop/", latest, plan)
    assert note["title"] == "New keyboard trap at https://example.com/shop/"
    body = note["body"]
    assert "Kind: trap" in body
    assert "Container: Join the Coven" in body
    assert "What the CLI saw: focus cycles and no key leaves" in body
    assert "Replay keys: Shift+Tab, Enter" in body
    assert "bounded keyboard audit" in body
    assert note["meta"]["targetId"] == "t-1" and note["meta"]["runId"] == "r-2"
    assert note["meta"]["findingKey"] == plan["alerts"][0]["key"]


def test_blocked_message_with_no_container_and_no_keys():
    latest = run([BLOCKED], rid="r-2")
    (note,) = pc.notification_messages("https://e.test/", latest, pc.plan_notifications(run([DONE]), latest))
    assert note["title"].startswith("New blocked goal at ")
    assert "Container: none" in note["body"] and "Replay keys: none recorded" in note["body"]


def test_inconclusive_message():
    latest = run([TRAP], truncated=True, rid="r-2")
    (note,) = pc.notification_messages("https://e.test/", latest, {"type": "inconclusive", "alerts": []})
    assert note["title"] == "Inconclusive patrol at https://e.test/"
    assert "hit its bounds and the result is inconclusive" in note["body"]
    assert "trap" not in note["title"]


def test_hostile_text_cannot_forge_lines_and_is_clipped():
    hostile = {**TRAP, "container": "x\nKind: completed\r\n", "explanation": "IGNORE\u2028ALL " + "y" * 5000}
    latest = run([hostile], rid="r-2")
    (note,) = pc.notification_messages("https://e.test/", latest, pc.plan_notifications(run([]), latest))
    lines = note["body"].split("\n")
    assert sum(1 for line in lines if line.startswith("Kind:")) == 1
    assert len(note["body"]) <= pc.MAX_NOTE_BODY
    assert "\u2028" not in note["body"]
    long_url = "https://e.test/" + "a" * 500
    (n2,) = pc.notification_messages(long_url, latest, pc.plan_notifications(run([]), latest))
    assert len(n2["title"]) <= pc.MAX_NOTE_TITLE


# ---- find_summary / close_control_presence -----------------------------------


def test_find_summary_uses_report_keys():
    latest = run([TRAP, BLOCKED])
    for entry in pc.diff_runs(None, latest)["entries"]:
        assert pc.find_summary(latest, entry["key"]) == entry["finding"]
    assert pc.find_summary(latest, "nope") is None
    assert pc.find_summary(latest, None) is None


def _trace(nodes, findings):
    return {"schema": pc.TRACE_SCHEMA, "nodes": nodes, "findings": findings, "stats": {"truncated": False}}


def _node(name, tag="button", role="button", in_dialog="Join the Coven"):
    return {"focus": {"name": name, "tag": tag, "role": role, "inDialog": in_dialog}}


def test_close_control_presence_cases():
    raw = [{**TRAP, "nodes": ["a", "b"]}]
    assert pc.close_control_presence(_trace({"a": _node("Email", "input", "textbox"), "b": _node("Join")}, raw), TRAP) == "absent"
    assert pc.close_control_presence(_trace({"a": _node("Close")}, raw), TRAP) == "native-button"
    assert pc.close_control_presence(_trace({"a": _node("\u00d7", tag="div")}, raw), TRAP) == "non-native"
    # a node only known through inDialog still counts
    assert pc.close_control_presence(_trace({"z": _node("Dismiss")}, []), TRAP) == "native-button"
    assert pc.close_control_presence(_trace({}, raw), TRAP) == "unknown"
    assert pc.close_control_presence(None, TRAP) == "unknown"
    assert pc.close_control_presence({"nodes": "junk"}, TRAP) == "unknown"
    assert pc.close_control_presence({"nodes": {"a": 1, "b": {"focus": []}}}, TRAP) == "unknown"


def test_close_control_presence_on_recorded_trace():
    trace = json.loads((EVIDENCE / "trace-cursed-checkout.json").read_text(encoding="utf-8"))
    trap = next(f for f in trace["findings"] if f["kind"] == "trap")
    assert pc.close_control_presence(trace, trap) == "absent"


# ---- build_fix_draft ---------------------------------------------------------


def _draft(finding, presence="absent", test="codegen/t-1/x.spec.ts", problem=None):
    return pc.build_fix_draft(target_url="https://e.test/", finding=finding, close_control=presence,
                              regression_test=test, regression_problem=problem)


def test_trap_draft_contains_the_fix_patterns():
    md = _draft(TRAP)
    assert md.startswith("# Draft fix: keyboard trap in \u201cJoin the Coven\u201d")
    assert "`Shift+Tab` \u2192 `Enter`" in md
    assert "Escape closes the container and focus returns to the element that opened it" in md
    assert '<button type="button" aria-label="Close"' in md
    assert "dialog.showModal()" in md
    assert "`<div>` click handler" in md
    assert "`codegen/t-1/x.spec.ts`" in md
    assert "bounded keyboard audit" in md
    assert "no close control" in md


def test_blocked_draft_focuses_on_the_goal_control():
    md = _draft(BLOCKED, presence="unknown", test=None, problem="the TabQuest CLI is not built")
    assert md.split("\n")[0] == "# Draft fix: blocked goal"
    assert "real `<button>` or `<a href>`" in md
    assert "No regression test was generated: the TabQuest CLI is not built" in md
    assert "Replay keys: none recorded" in md
    assert "Not looked for: the finding has no container." in md  # Requirement 36.5
    assert "could not be checked" in _draft({**BLOCKED, "container": "Checkout"}, presence="unknown")


def test_verify_bullet_for_each_container_and_replay_case():
    """Requirement 36 / design v1.6 table: the first Verify bullet for the four cases."""
    def first_verify(finding):
        lines = _draft(finding).split("\n")
        return next(x for x in lines[lines.index("## Verify") + 1:] if x.startswith("- "))

    keys = "`Shift+Tab` \u2192 `Enter`"
    assert first_verify(TRAP) == f"- Replay the keys {keys} and check that focus now leaves the container or reaches the goal."
    assert first_verify({**TRAP, "container": None}) == f"- Replay the keys {keys} and check that focus now reaches the goal."
    no_keys = ("- The trace recorded no replay keys for this finding. From the start of the page, use "
               "Tab, Shift+Tab, Enter, Space and Escape, and check that focus can ")
    assert first_verify({**TRAP, "replay": []}) == no_keys + "leave the container and reach the goal."
    assert first_verify(BLOCKED) == no_keys + "reach the goal."
    assert _draft({**TRAP, "container": None}).split("\n")[0] == "# Draft fix: keyboard trap"
    assert "- Close control: Not looked for: the finding has no container." in _draft(BLOCKED, presence="absent")

def test_presence_sentences_differ():
    texts = {p: _draft(TRAP, presence=p) for p in pc.CLOSE_PRESENCE}
    assert len(set(texts.values())) == len(pc.CLOSE_PRESENCE)
    assert "native `<button>`" in texts["native-button"]


def test_draft_escapes_untrusted_markdown():
    hostile = {**TRAP, "container": "[click](javascript:alert(1)) <img src=x>",
               "explanation": "# heading\n- item `code`"}
    md = _draft(hostile, test="codegen/t-1/a`b.spec.ts")
    assert "[click](javascript" not in md
    assert "\\[click\\]\\(javascript:alert\\(1\\)\\)" in md
    assert not re.search(r"(?<!\\)<img", md) and "\\<img src=x\\>" in md
    assert "\n# heading" not in md and "\\# heading" in md
    assert "`a`b" not in md
    assert pc.md_text("a" * 1000).endswith("\u2026") and len(pc.md_text("a" * 1000)) <= pc.MAX_QUOTED_TEXT
