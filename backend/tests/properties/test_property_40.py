"""Property 40: history is the stored runs, with each change against the previous usable run.

Validates: Requirements 44.1, 44.2, 44.3 (spec .kiro/specs/tabquest-patrol/, issue #42).
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as s

from backend import patrol_core as pc
from backend.tests import strategies as gen

UNUSABLE = ("error", "not-run")


def _counts(diff: dict) -> dict:
    out = {"new": 0, "fixed": 0, "unchanged": 0, "unseen": 0}
    for e in diff["entries"]:
        out[e["status"]] += 1
    return out


@s.composite
def stored_runs(draw) -> list[dict]:
    runs = draw(s.lists(gen.notify_runs, max_size=8))
    # unique run ids and start times in order, as the store has them
    return [
        {**r, "runId": f"r-{i:02d}", "startedAt": f"2026-01-01T00:{i:02d}:00Z"} for i, r in enumerate(runs)
    ]


@given(runs=stored_runs())
def test_property_40_history_matches_runs_and_diffs(runs):
    history = pc.run_history(runs)
    # one entry per run, newest first, same ids and statuses (written from the spec, not the code)
    assert [h["runId"] for h in history] == [r["runId"] for r in reversed(runs)]
    assert [h["status"] for h in history] == [r["verdict"]["status"] for r in reversed(runs)]
    assert [h["startedAt"] for h in history] == [r["startedAt"] for r in reversed(runs)]
    assert [h["exitCode"] for h in history] == [r.get("exitCode") for r in reversed(runs)]
    assert [h["findingCount"] for h in history] == [len(r["verdict"].get("findings") or []) for r in reversed(runs)]
    by_id = {h["runId"]: h for h in history}
    previous = None
    for run in runs:
        entry = by_id[run["runId"]]
        if run["verdict"]["status"] in UNUSABLE:
            assert entry["change"] is None
            continue
        if previous is None:
            assert entry["change"] == {"baseline": True, "new": len(pc.report_diff(None, run)["entries"]),
                                       "fixed": 0, "unchanged": 0, "unseen": 0}
        else:
            assert entry["change"] == {"baseline": False, **_counts(pc.report_diff(previous, run))}
        previous = run
    # the newest usable entry agrees with the report's own diff
    usable = [r for r in runs if r["verdict"]["status"] not in UNUSABLE]
    if usable:
        earlier = usable[-2] if len(usable) >= 2 else None
        newest = by_id[usable[-1]["runId"]]["change"]
        assert {k: newest[k] for k in ("new", "fixed", "unchanged", "unseen")} == _counts(
            pc.report_diff(earlier, usable[-1])
        )
