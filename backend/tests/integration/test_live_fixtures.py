"""Opt-in live test: needs TABQUEST_HOME (a built TabQuest checkout), PATROL_E2E=1 and network access."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from backend import routes, storage

BASE_URL = "https://haadesx.github.io/Kiroween26/fixtures/"
EXPECTED = {
    "cursed-checkout": "trap",
    "cursed-checkout-fixed": "completed",
    "haunted-settings": "completed",
}

pytestmark = pytest.mark.skipif(
    not (os.environ.get("TABQUEST_HOME") and os.environ.get("PATROL_E2E") == "1" and shutil.which("node")),
    reason="set TABQUEST_HOME and PATROL_E2E=1 (and have node) to run the live fixture test",
)


@pytest.mark.parametrize("task", sorted(EXPECTED))
def test_live_task_produces_run_and_trace(task, tmp_path):
    storage.bind(tmp_path / "data")
    routes.reset_busy()
    try:
        task_path = Path(os.environ["TABQUEST_HOME"]) / "tasks" / f"{task}.task.json"
        added = routes.targets_add({"url": BASE_URL, "taskPath": str(task_path)})
        assert added.status == 201, added.body
        tid = added.body["targetId"]
        run = routes.run_targets({"targetId": tid})
        assert run.status == 200, run.body
        store = storage.read_store()
        (record,) = store["runs"][tid]
        assert record["verdict"]["status"] == EXPECTED[task]
        assert record["tracePath"] and storage.resolve_stored(record["tracePath"]).is_file()
    finally:
        storage.unbind()
        routes.reset_busy()
