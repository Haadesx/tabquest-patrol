"""Opt-in live acceptance run against the Kiroween fixture site.

Runs only when ``TABQUEST_HOME`` is set and ``PATROL_E2E=1``. It calls the
backend's own route functions (no gateway, no simulation) with a temporary
Storage_Dir, so the TabQuest CLI really explores the fixture pages.

Writes ``docs/live-acceptance.md`` and the report JSON under ``docs/evidence/``.
Usage: ``PATROL_E2E=1 TABQUEST_HOME=<checkout> python scripts/live_acceptance.py``
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import routes, storage  # noqa: E402

BASE_URL = "https://haadesx.github.io/Kiroween26/fixtures/"
TASKS = {
    "cursed-checkout": "trap",
    # The fixed pages keep a correct modal (intentional-loop) alongside a completed Finding. The
    # Verdict precedence (trap > blocked > focus-lost > completed > intentional-loop) reports completed.
    "cursed-checkout-fixed": "completed",
    "haunted-settings": "completed",
}
DOC = ROOT / "docs" / "live-acceptance.md"
EVIDENCE = ROOT / "docs" / "evidence"


def enabled() -> bool:
    return bool(os.environ.get("TABQUEST_HOME")) and os.environ.get("PATROL_E2E") == "1"


def write_not_performed(reason: str) -> None:
    DOC.parent.mkdir(parents=True, exist_ok=True)
    DOC.write_text(f"# Live acceptance\n\nNot performed: {reason}\n", encoding="utf-8")


def tabquest_commit(home: Path) -> str:
    try:
        out = subprocess.run(["git", "-C", str(home), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def add(task_path: Path) -> str:
    r = routes.targets_add({"url": BASE_URL, "taskPath": str(task_path)})
    assert r.status == 201, r.body
    return r.body["targetId"]


def run_one(target_id: str) -> dict:
    r = routes.run_targets({"targetId": target_id})
    assert r.status == 200, r.body
    (result,) = r.body["results"]
    return result


def report_for(target_id: str) -> dict:
    r = routes.report(target_id)
    assert r.status == 200, r.body
    return r.body["reports"][0]


def set_task(target_id: str, task_path: Path) -> None:
    def apply(store: dict) -> None:
        for t in store["targets"]:
            if t["targetId"] == target_id:
                t["taskRef"] = {"kind": "provided", "taskPath": str(task_path.resolve())}

    storage.mutate_store(apply)


def kinds(report: dict) -> list[str]:
    return [f["kind"] for f in report["verdict"].get("findings", [])]


def main() -> int:
    home_env = os.environ.get("TABQUEST_HOME")
    if not enabled():
        write_not_performed("TABQUEST_HOME is not set or PATROL_E2E is not 1, so the opt-in run was skipped.")
        print("skipped: set TABQUEST_HOME and PATROL_E2E=1")
        return 0
    home = Path(home_env)  # type: ignore[arg-type]
    tmp = Path(tempfile.mkdtemp(prefix="patrol-live-"))
    try:
        storage.bind(tmp / "data")
        routes.reset_busy()
        paths = {name: home / "tasks" / f"{name}.task.json" for name in TASKS}
        for name, p in paths.items():
            if not p.is_file():
                write_not_performed(f"task file {name}.task.json was not found in the TabQuest checkout.")
                return 1

        results: dict[str, dict] = {}
        ids = {name: add(p) for name, p in paths.items()}
        for name, tid in ids.items():
            results[name] = {"run": run_one(tid), "report": report_for(tid)}

        # Successive Runs of one Target: the cursed page, then its fixed counterpart.
        seq = add(paths["cursed-checkout"])
        first = run_one(seq)
        first_report = report_for(seq)
        set_task(seq, paths["cursed-checkout-fixed"])
        second = run_one(seq)
        second_report = report_for(seq)

        state = routes.state_read().body
        listing = routes.targets_list().body
        full_report = routes.report().body

        store = storage.read_store()
        trace_files = {}
        for tid, runs in store["runs"].items():
            for run in runs:
                if run.get("tracePath"):
                    trace_files[run["runId"]] = storage.resolve_stored(run["tracePath"]).is_file()
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        for name, data in results.items():
            (EVIDENCE / f"report-{name}.json").write_text(json.dumps(data["report"], indent=2), encoding="utf-8")
        (EVIDENCE / "report-sequence-first.json").write_text(json.dumps(first_report, indent=2), encoding="utf-8")
        (EVIDENCE / "report-sequence-second.json").write_text(json.dumps(second_report, indent=2), encoding="utf-8")
        (EVIDENCE / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        (EVIDENCE / "targets.json").write_text(json.dumps(listing, indent=2), encoding="utf-8")
        (EVIDENCE / "report-all.json").write_text(json.dumps(full_report, indent=2), encoding="utf-8")
        names_by_id = {tid: name for name, tid in ids.items()}
        for tid, name in names_by_id.items():
            for run in store["runs"].get(tid, []):
                if run.get("tracePath"):
                    shutil.copy(storage.resolve_stored(run["tracePath"]), EVIDENCE / f"trace-{name}.json")

        lines = [
            "# Live acceptance",
            "",
            f"- Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
            f"- OS: {platform.platform()}",
            f"- TabQuest commit: {tabquest_commit(home)}",
            f"- Base URL: {BASE_URL}",
            "- Driven through the backend's own route functions (`run_targets`, `report`, `state_read`, `targets_list`), with the real TabQuest CLI. Nothing is simulated.",
            "- This is a bounded keyboard audit, not a WCAG compliance check.",
            "- cursed-checkout-fixed and haunted-settings: the Verdict is completed. A working modal is not a problem, so precedence ranks completed above intentional-loop. Their Findings still include an `intentional-loop` Finding, which the UI shows as an \"intentional loop (escapable modal)\" note.",
            "",
            "| Task | Exit code | Verdict status | Finding kinds | Expected | Match |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
        ok = True
        for name, expected in TASKS.items():
            run, rep = results[name]["run"], results[name]["report"]
            match = rep["verdict"]["status"] == expected
            ok = ok and match
            if name == "cursed-checkout-fixed":
                ok = ok and "intentional-loop" in kinds(rep)
            lines.append(f"| {name} | {run['exitCode']} | {rep['verdict']['status']} | {', '.join(kinds(rep)) or 'none'} | {expected} | {'yes' if match else 'NO'} |")
        base_flag = second_report["diff"]["baseline"] if second_report["diff"] else None
        counts = second_report["counts"]
        lines += [
            "",
            "## Successive Runs of one Target (cursed-checkout, then cursed-checkout-fixed)",
            "",
            f"- Run 1: exit {first['exitCode']}, status {first_report['verdict']['status']}, baseline {first_report['diff']['baseline']}",
            f"- Run 2: exit {second['exitCode']}, status {second_report['verdict']['status']}, baseline {base_flag}, diff counts new={counts['new']} fixed={counts['fixed']} unchanged={counts['unchanged']}",
            f"- Second report marked baseline: {'yes (unexpected)' if base_flag else 'no'}",
            "",
            "## Trace files beside the store",
            "",
        ]
        lines += [f"- {rid}: {'present' if present else 'MISSING'}" for rid, present in trace_files.items()]
        lines += [
            "",
            "## UI data (one room per Target)",
            "",
            "`state` and `report` output at the end of the run; the room status equals the recorded Verdict status.",
            "",
            "| Target URL | Room status |",
            "| --- | --- |",
        ]
        lines += [f"| {r['url']} (target {r['targetId']}) | {r['verdict']['status']} |" for r in full_report["reports"]]
        lines += ["", "```json", json.dumps(state, indent=2), "```", "", f"Report JSON is saved under `docs/evidence/`.", ""]
        DOC.write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines))
        return 0 if ok and all(trace_files.values()) and not base_flag else 1
    finally:
        storage.unbind()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
