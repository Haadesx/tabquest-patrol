"""scripts/setup_tabquest.py (spec Requirement 39, issue #28).

git runs for real against a local repository that stands in for TabQuest; pnpm and
node are recorded, not run (the real run is in the PR description).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from backend.tests import setup_script as h

st = h.load()


def run_main(dest: Path, rec: h.Recorder, url: str, ref: str, which=h.fake_which):
    lines: list[str] = []
    code = st.main([str(dest)], run=rec, which=which, out=lines.append, url=url, ref=ref)
    return code, "\n".join(lines)


def step_argvs(rec: h.Recorder) -> list[tuple[str, ...]]:
    return [a for a in rec.commands() if a[0] != "git-path"]


EXPECTED_TAIL = [
    ("pnpm-path", "install", "--frozen-lockfile"),
    ("pnpm-path", "build"),
    ("pnpm-path", "--filter", "@tabquest/explorer", "exec", "playwright", "install", "chromium"),
]


def test_pinned_ref_is_a_full_sha_and_the_v1_tag():
    assert re.fullmatch(r"[0-9a-f]{40}", st.PINNED_REF)
    assert st.PINNED_LABEL == "v1.0-submission"
    assert st.normalise_repo_url(st.REPO_URL) == "https://github.com/haadesx/kiroween26"


def test_fresh_folder_clones_checks_out_builds_and_prints_home(tmp_path):
    origin, shas = h.make_origin(tmp_path)
    dest = tmp_path / "new" / "tabquest"
    rec = h.Recorder(real_git=True)
    code, text = run_main(dest, rec, str(origin), shas[0])
    assert code == 0, text
    assert h.git("rev-parse", "HEAD", cwd=dest) == shas[0]
    assert (dest / "package.json").is_file()
    git_cmds = [a[1:] for a in rec.commands() if a[0] == "git-path"]
    assert git_cmds[0][:2] == ("clone", "--no-checkout")
    assert git_cmds[1][-3:] == ("checkout", "--detach", shas[0])
    argvs = step_argvs(rec)
    assert argvs[:3] == EXPECTED_TAIL
    assert argvs[3] == ("node-path", str(dest.resolve() / "packages" / "cli" / "dist" / "bin.js"), "--help")
    assert argvs[4][:2] == ("node-path", "-e") and "chromium.launch()" in argvs[4][2]
    cwds = [c for a, c, cap in rec.calls if not cap and a[0] != "git-path"]
    assert cwds[:4] == [dest.resolve()] * 4
    assert cwds[4] == dest.resolve() / "packages" / "explorer"
    assert f"TABQUEST_HOME = {dest.resolve()}" in text


def test_second_run_reuses_the_checkout_without_cloning(tmp_path):
    origin, shas = h.make_origin(tmp_path)
    dest = tmp_path / "tq"
    assert run_main(dest, h.Recorder(real_git=True), str(origin), shas[0])[0] == 0
    rec = h.Recorder(real_git=True)
    code, text = run_main(dest, rec, str(origin), shas[0])
    assert code == 0, text
    assert "reusing it" in text
    assert not [a for a in rec.commands() if a[0] == "git-path"]  # no clone, no checkout
    assert step_argvs(rec)[:3] == EXPECTED_TAIL
    assert f"TABQUEST_HOME = {dest.resolve()}" in text


def test_existing_empty_folder_is_cloned_into(tmp_path):
    origin, shas = h.make_origin(tmp_path)
    dest = tmp_path / "empty"
    dest.mkdir()
    code, text = run_main(dest, h.Recorder(real_git=True), str(origin), shas[0])
    assert code == 0, text
    assert h.git("rev-parse", "HEAD", cwd=dest) == shas[0]


def test_stopped_clone_is_resumed(tmp_path):
    origin, shas = h.make_origin(tmp_path, commits=2)
    dest = tmp_path / "half"
    h.git("clone", "-q", "--no-checkout", str(origin), str(dest), cwd=tmp_path)
    rec = h.Recorder(real_git=True)
    code, text = run_main(dest, rec, str(origin), shas[0])
    assert code == 0, text
    assert "unfinished download" in text
    git_cmds = [a[1:] for a in rec.commands() if a[0] == "git-path"]
    assert len(git_cmds) == 1 and git_cmds[0][-3:] == ("checkout", "--detach", shas[0])
    assert h.git("rev-parse", "HEAD", cwd=dest) == shas[0]


def test_checkout_at_another_commit_is_refused_and_left_alone(tmp_path):
    origin, shas = h.make_origin(tmp_path, commits=2)
    dest = tmp_path / "mine"
    h.git("clone", "-q", str(origin), str(dest), cwd=tmp_path)  # HEAD at shas[1]
    rec = h.Recorder(real_git=True)
    code, text = run_main(dest, rec, str(origin), shas[0])
    assert code == 2
    assert shas[1][:7] in text and shas[0][:7] in text and "Nothing was changed" in text
    assert h.git("rev-parse", "HEAD", cwd=dest) == shas[1]
    assert not rec.commands()


def test_checkout_of_another_repository_is_refused(tmp_path):
    origin, shas = h.make_origin(tmp_path)
    dest = tmp_path / "other"
    h.git("clone", "-q", str(origin), str(dest), cwd=tmp_path)
    rec = h.Recorder(real_git=True)
    code, text = run_main(dest, rec, "https://example.invalid/someone/else.git", shas[0])
    assert code == 2 and "another repository" in text
    assert not rec.commands()


def test_file_as_destination_is_refused_unchanged(tmp_path):
    dest = tmp_path / "notes.txt"
    dest.write_bytes(b"keep me")
    rec = h.Recorder()
    code, text = run_main(dest, rec, "u", "a" * 40)
    assert code == 2 and "is a file" in text
    assert dest.read_bytes() == b"keep me"
    assert not rec.commands()


@pytest.mark.parametrize("missing", ["git", "node", "pnpm"])
def test_missing_tool_stops_before_the_destination(tmp_path, missing):
    dest = tmp_path / "never"
    rec = h.Recorder()
    which = lambda name: None if name == missing else h.fake_which(name)  # noqa: E731
    code, text = run_main(dest, rec, "u", "a" * 40, which=which)
    assert code == 2
    assert f"{missing} was not found on PATH" in text and st.TOOL_HELP[missing] in text
    assert not dest.exists() and not rec.commands()


@pytest.mark.parametrize("version", ["v20.18.0", "v18.0.0", "garbage", ""])
def test_old_or_unreadable_node_stops(tmp_path, version):
    dest = tmp_path / "never"
    rec = h.Recorder(node_version=version)
    code, text = run_main(dest, rec, "u", "a" * 40)
    assert code == 2 and "Node.js 22 or later" in text
    assert not dest.exists() and not rec.commands()


@pytest.mark.parametrize(
    "needle,step_number,label",
    [("install", 3, "Install dependencies"), ("build", 4, "Build TabQuest"),
     ("chromium", 5, "Install Playwright's Chromium"), ("--help", 6, "Check that the TabQuest CLI runs"),
     ("-e", 7, "Check that Chromium launches")],
)
def test_failing_step_stops_with_exit_1_and_a_readable_message(tmp_path, needle, step_number, label):
    origin, shas = h.make_origin(tmp_path)
    dest = tmp_path / "tq"
    rec = h.Recorder(real_git=True, fail={needle: 7})
    code, text = run_main(dest, rec, str(origin), shas[0])
    assert code == 1
    assert f"Step {step_number} failed: {label} (exit code 7)." in text
    assert "Nothing was deleted" in text and "TABQUEST_HOME =" not in text
    assert len(step_argvs(rec)) == step_number - 2  # nothing after the failed step ran
    assert (dest / ".git").exists()  # the clone is kept for the next run
    if needle == "chromium":
        assert "install-deps" in text


def test_default_run_uses_an_argument_list_and_no_shell(monkeypatch):
    seen = {}

    def fake(argv, **kwargs):
        seen["argv"], seen["kwargs"] = argv, kwargs
        return subprocess.CompletedProcess(argv, 0, stdout="ok")

    monkeypatch.setattr(st.subprocess, "run", fake)
    assert st.default_run(["a b", "c;d"], None, True) == (0, "ok")
    assert seen["argv"] == ["a b", "c;d"] and seen["kwargs"]["shell"] is False


def test_default_run_reports_a_program_that_cannot_start():
    code, text = st.default_run(["/definitely/not/a/program-xyz"], None, True)
    assert code == 127 and text


def test_script_source_never_uses_a_shell():
    src = h.SCRIPT.read_text(encoding="utf-8")
    assert "shell=True" not in src and "os.system" not in src and "Popen(" not in src


@pytest.mark.parametrize(
    "text,major", [("v22.11.0\n", 22), ("v26.14.0", 26), ("22.1.0", 22), ("v8.9", 8), ("", None), ("vx.1", None)]
)
def test_parse_node_major(text, major):
    assert st.parse_node_major(text) == major


@pytest.mark.parametrize(
    "url",
    ["https://github.com/Haadesx/Kiroween26", "https://github.com/haadesx/kiroween26.git",
     "https://github.com/Haadesx/Kiroween26/", "git@github.com:Haadesx/Kiroween26.git"],
)
def test_repo_url_forms_match(url):
    assert st.normalise_repo_url(url) == st.normalise_repo_url(st.REPO_URL)


def test_help_runs_without_touching_anything(tmp_path):
    import sys

    proc = subprocess.run([sys.executable, str(h.SCRIPT), "--help"], cwd=tmp_path, capture_output=True,
                          text=True, check=False, shell=False)
    assert proc.returncode == 0 and "TABQUEST_HOME" in proc.stdout
    assert list(tmp_path.iterdir()) == []
