import json
import os
import threading
from pathlib import Path

import pytest

from backend import patrol_core as pc
from backend import storage


@pytest.fixture()
def base(tmp_path):
    storage.bind(tmp_path / "data")
    yield tmp_path / "data"
    storage.unbind()


def _target(tid):
    return {
        "targetId": tid,
        "url": "https://example.com/",
        "taskRef": {"kind": "generated", "taskPath": f"tasks/{tid}.json"},
        "createdAt": "2026-01-01T00:00:00Z",
    }


def _run(tid, n, trace=None):
    return {
        "runId": f"r-{n}",
        "targetId": tid,
        "startedAt": "2026-01-01T00:00:00Z",
        "exitCode": 0,
        "verdict": {"status": "inconclusive", "reason": "no-findings", "findings": []},
        "tracePath": trace,
    }


def test_missing_file_reads_empty(base):
    assert storage.read_store() == pc.empty_store()
    assert not (base / "store.json").exists()


def test_mutation_writes_and_reads_back(base):
    storage.mutate_store(lambda s: s["targets"].append(_target("t-1")))
    assert storage.read_store()["targets"][0]["targetId"] == "t-1"
    assert not list(base.glob("*.tmp"))


def test_invalid_mutation_leaves_file_unchanged(base):
    storage.mutate_store(lambda s: s["targets"].append(_target("t-1")))
    before = (base / "store.json").read_bytes()
    with pytest.raises(storage.StorageError):
        storage.mutate_store(lambda s: s["targets"].append({"targetId": "BAD"}))
    assert (base / "store.json").read_bytes() == before


def test_failure_during_replace_leaves_no_partial_file(base, monkeypatch):
    storage.mutate_store(lambda s: s["targets"].append(_target("t-1")))
    before = (base / "store.json").read_bytes()

    def boom(*a, **k):
        raise OSError("disk gone")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        storage.mutate_store(lambda s: s["targets"].append(_target("t-2")))
    monkeypatch.undo()
    assert (base / "store.json").read_bytes() == before
    assert not list(base.glob("*.tmp"))


def test_function_error_writes_nothing(base):
    def bad(s):
        s["targets"].append(_target("t-1"))
        raise RuntimeError("stop")

    with pytest.raises(RuntimeError):
        storage.mutate_store(bad)
    assert not (base / "store.json").exists()


def test_concurrent_writers_lose_no_update(base):
    def add(i):
        storage.mutate_store(lambda s: s["targets"].append(_target(f"t-{i}")))

    threads = [threading.Thread(target=add, args=(i,)) for i in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(storage.read_store()["targets"]) == 12


def test_newer_schema_refused_without_modification(base):
    path = base / "store.json"
    path.write_text(json.dumps({"schemaVersion": 99}), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(storage.StorageError) as e:
        storage.mutate_store(lambda s: None)
    assert "99" in str(e.value)
    with pytest.raises(storage.StorageError):
        storage.read_store()
    assert path.read_bytes() == before


def test_invalid_content_names_field_and_is_untouched(base):
    path = base / "store.json"
    path.write_text(json.dumps({"schemaVersion": 1, "state": {}, "targets": "x", "runs": {}}), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(storage.StorageError) as e:
        storage.read_store()
    assert e.value.field == "targets"
    assert path.read_bytes() == before


def test_retention_deletes_old_trace_files(base):
    def seed(s):
        s["targets"].append(_target("t-1"))
        s["runs"]["t-1"] = []
        for n in range(25):
            rel = f"traces/r-{n}.json"
            (base / rel).write_text("{}", encoding="utf-8")
            s["runs"]["t-1"].append(_run("t-1", n, rel))

    storage.mutate_store(seed)
    runs = storage.read_store()["runs"]["t-1"]
    assert [r["runId"] for r in runs] == [f"r-{n}" for n in range(5, 25)]
    for n in range(5):
        assert not (base / f"traces/r-{n}.json").exists()
    for n in range(5, 25):
        assert (base / f"traces/r-{n}.json").exists()


def test_path_escape_rejected(base):
    with pytest.raises(storage.PathEscapeError):
        storage.resolve_inside(base, "../outside.json")
    with pytest.raises(storage.PathEscapeError):
        storage.resolve_stored("traces/../../x")
    with pytest.raises(storage.StorageError):
        storage.safe_segment("../x")
    with pytest.raises(storage.StorageError):
        storage.write_task_file("A/b", {})


def test_oversized_trace_not_read(base):
    (base / "traces" / "big.json").write_bytes(b"x" * 100)
    with pytest.raises(storage.TraceTooLargeError):
        storage.read_trace_json("traces/big.json", max_bytes=10)


def test_resolve_storage_dir_creates(tmp_path):
    class Ctx:
        data_dir = str(tmp_path / "a" / "b")

    p = storage.resolve_storage_dir(Ctx())
    assert p.is_dir() and isinstance(p, Path)
