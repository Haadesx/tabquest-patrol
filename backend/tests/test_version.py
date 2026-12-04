"""One version everywhere (spec Requirement 41, issue #32)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from backend import mcp_server

ROOT = Path(__file__).resolve().parents[2]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
ENTRY = re.compile(r"^## (\d+\.\d+\.\d+) - (\d{4}-\d{2}-\d{2})\s*$", re.M)


def _json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _versions() -> dict[str, str]:
    lock = _json("ui/package-lock.json")
    return {
        "app.json": _json("app.json")["version"],
        "ui/package.json": _json("ui/package.json")["version"],
        "ui/package-lock.json": lock["version"],
        "ui/package-lock.json packages['']": lock["packages"][""]["version"],
        "mcp_server.SERVER_VERSION": mcp_server.SERVER_VERSION,
    }


def _changelog() -> str:
    path = ROOT / "CHANGELOG.md"
    assert path.is_file(), "CHANGELOG.md is missing"
    return path.read_text(encoding="utf-8")


def test_all_version_fields_agree():
    versions = _versions()
    assert all(SEMVER.match(v) for v in versions.values()), versions
    assert len(set(versions.values())) == 1, versions


def test_changelog_is_newest_first_and_names_prs():
    text = _changelog()
    entries = ENTRY.findall(text)
    assert len(entries) >= 2, "no '## <version> - <date>' entries"
    keys = [tuple(int(x) for x in v.split(".")) for v, _ in entries]
    assert keys == sorted(keys, reverse=True) and len(set(keys)) == len(keys), keys
    dates = [d for _, d in entries]
    assert dates == sorted(dates, reverse=True), dates
    bodies = ENTRY.split(text)[3::3]
    assert len(bodies) == len(entries)
    for (version, _), body in zip(entries, bodies):
        assert re.search(r"#\d+", body), f"{version} names no pull request"


def test_newest_changelog_entry_is_the_version_and_the_newest_spec_section():
    newest = ENTRY.findall(_changelog())[0][0]
    assert newest == _versions()["app.json"]
    spec = (ROOT / ".kiro" / "specs" / "tabquest-patrol" / "requirements.md").read_text(encoding="utf-8")
    sections = [tuple(int(x) for x in m) for m in re.findall(r"^## v(\d+)\.(\d+)\b", spec, re.M)]
    assert sections, "the spec has no ## vX.Y sections"
    assert ".".join(map(str, max(sections))) == ".".join(newest.split(".")[:2])
