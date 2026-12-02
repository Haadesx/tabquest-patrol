"""Shared fixtures for route tests: temp Storage_Dir and a fake TabQuest home."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from backend import cli_runner, routes, storage

FAKE = Path(__file__).parent / "fixtures" / "fake_bin.js"
HAS_NODE = shutil.which("node") is not None
needs_node = pytest.mark.skipif(not HAS_NODE, reason="node is not on PATH; the fake CLI cannot run")


@pytest.fixture()
def data_dir(tmp_path):
    d = tmp_path / "data"
    storage.bind(d)
    routes.reset_busy()
    yield d
    storage.unbind()
    routes.reset_busy()


@pytest.fixture()
def home(tmp_path):
    dist = tmp_path / "tq" / "packages" / "cli" / "dist"
    dist.mkdir(parents=True)
    shutil.copy(FAKE, dist / "bin.js")
    return tmp_path / "tq"


@pytest.fixture()
def configured(data_dir, home, monkeypatch):
    """Storage bound, TABQUEST_HOME set through the state route."""
    monkeypatch.delenv("TABQUEST_HOME", raising=False)
    r = routes.state_write({"tabquestHome": str(home)})
    assert r.status == 200, r.body
    return data_dir


def add_target(goal="Order placed", url="https://example.com/shop/") -> str:
    r = routes.targets_add({"url": url, "goalText": goal})
    assert r.status == 201, r.body
    return r.body["targetId"]


def dump(resp) -> str:
    # undo JSON backslash escaping so Windows paths can be searched for as written
    return json.dumps(resp.body).replace("\\\\", "\\")


class SpawnSpy:
    """Fails the test if any process is started."""

    def __init__(self, monkeypatch):
        self.calls = 0

        def boom(*a, **k):
            self.calls += 1
            raise AssertionError("a process was started")

        monkeypatch.setattr(cli_runner.subprocess, "Popen", boom)

