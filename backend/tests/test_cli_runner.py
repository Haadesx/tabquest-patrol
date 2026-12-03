import json
import shutil
import subprocess
from pathlib import Path

import pytest

from backend import cli_runner

FAKE = Path(__file__).parent / "fixtures" / "fake_bin.js"
HAS_NODE = shutil.which("node") is not None
needs_node = pytest.mark.skipif(not HAS_NODE, reason="node is not on PATH; the fake CLI cannot run")


@pytest.fixture()
def home(tmp_path):
    dist = tmp_path / "tq" / "packages" / "cli" / "dist"
    dist.mkdir(parents=True)
    shutil.copy(FAKE, dist / "bin.js")
    return tmp_path / "tq"


@pytest.fixture()
def cli(home):
    return cli_runner.resolve_cli(str(home)) if HAS_NODE else None


# ---- preflight (no process needed except node lookup) ----------------------


@pytest.mark.parametrize("value", [None, "", "   "])
def test_unset_home_names_variable(value):
    with pytest.raises(cli_runner.CliError) as e:
        cli_runner.resolve_cli(value)
    assert e.value.code == cli_runner.CliError.TABQUEST_HOME_UNSET
    assert "TABQUEST_HOME" in e.value.message


def test_unbuilt_cli_states_build_step(tmp_path):
    with pytest.raises(cli_runner.CliError) as e:
        cli_runner.resolve_cli(str(tmp_path))
    assert e.value.code == cli_runner.CliError.CLI_NOT_BUILT
    assert "not built" in e.value.message and "pnpm build" in e.value.message


def test_unbuilt_cli_steps_work_in_any_shell(tmp_path):
    # Requirement 38.1/38.2: plain words plus the Quick start step 1 commands, no POSIX-only syntax.
    with pytest.raises(cli_runner.CliError) as e:
        cli_runner.resolve_cli(str(tmp_path))
    msg = e.value.message
    assert "open a terminal in the TabQuest checkout that TABQUEST_HOME points at" in msg
    assert msg.index("pnpm install --frozen-lockfile") < msg.index("pnpm build")
    assert "$" not in msg and "&&" not in msg


def test_missing_node_states_node_required(home, monkeypatch):
    monkeypatch.setattr(cli_runner.shutil, "which", lambda name: None)
    with pytest.raises(cli_runner.CliError) as e:
        cli_runner.resolve_cli(str(home))
    assert e.value.code == cli_runner.CliError.NODE_MISSING
    assert "Node" in e.value.message


# ---- spies (no real process) -----------------------------------------------


def test_popen_uses_arg_list_and_no_shell(monkeypatch, tmp_path):
    seen = {}

    class FakeProc:
        pid = 1
        returncode = 0

        def wait(self, timeout=None):
            return 0

        def poll(self):
            return 0

    def spy(argv, **kwargs):
        seen["argv"] = argv
        seen["kwargs"] = kwargs
        return FakeProc()

    monkeypatch.setattr(cli_runner.subprocess, "Popen", spy)
    paths = cli_runner.CliPaths(node="node", bin_js="bin.js")
    r = cli_runner.run_explore("t.json", "https://a.test", "out.json", 5, cli=paths)
    assert r.exit_code == 0
    assert isinstance(seen["argv"], list)
    assert seen["kwargs"]["shell"] is False
    assert seen["argv"][:3] == ["node", "bin.js", "explore"]
    r = cli_runner.run_codegen("out.json", "d", 5, cli=paths)
    assert seen["argv"][2:] == ["codegen", "out.json", "--out", "d"]
    assert seen["kwargs"]["shell"] is False


# ---- real processes through the fake CLI -----------------------------------


@needs_node
@pytest.mark.parametrize("code", [0, 1, 2])
def test_exit_codes_returned(cli, tmp_path, monkeypatch, code):
    monkeypatch.setenv("FAKE_EXIT", str(code))
    out = tmp_path / "trace.json"
    r = cli_runner.run_explore("task.json", "https://a.test", out, 30, cli=cli)
    assert r.exit_code == code and not r.timed_out
    assert out.exists() == (code != 2)


@needs_node
def test_timeout_terminates_child_and_sets_flag(cli, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_SLEEP_MS", "20000")
    r = cli_runner.run_explore("task.json", "https://a.test", tmp_path / "t.json", 0.5, cli=cli)
    assert r.timed_out and r.exit_code is None
    assert cli_runner.inflight_count() == 0


@needs_node
def test_output_truncated_at_maximum(cli, tmp_path, monkeypatch):
    monkeypatch.setenv("FAKE_OUTPUT_BYTES", str(cli_runner.MAX_OUTPUT_BYTES + 5000))
    r = cli_runner.run_explore("task.json", "https://a.test", tmp_path / "t.json", 30, cli=cli)
    assert len(r.output.encode()) == cli_runner.MAX_OUTPUT_BYTES
    assert r.truncated_bytes == 5000


@needs_node
def test_url_with_shell_metacharacters_is_one_argument(cli, tmp_path, monkeypatch):
    argv_file = tmp_path / "argv.json"
    monkeypatch.setenv("FAKE_ARGV_FILE", str(argv_file))
    nasty = "https://a.test/?q=1&x=$(whoami);rm -rf /|`id` \"q\""
    cli_runner.run_explore("task.json", nasty, tmp_path / "t.json", 30, cli=cli)
    args = json.loads(argv_file.read_text())
    assert args == ["explore", "task.json", "--base", nasty, "--out", str(tmp_path / "t.json")]


@needs_node
def test_codegen_writes_spec(cli, tmp_path, monkeypatch):
    trace = tmp_path / "t.json"
    cli_runner.run_explore("task.json", "https://a.test", trace, 30, cli=cli)
    out = tmp_path / "gen"
    r = cli_runner.run_codegen(trace, out, 30, cli=cli)
    assert r.exit_code == 0
    assert (out / "fake.spec.ts").is_file()


@needs_node
def test_terminate_all_stops_inflight(cli, tmp_path, monkeypatch):
    import threading
    import time

    monkeypatch.setenv("FAKE_SLEEP_MS", "20000")
    result = {}

    def go():
        result["r"] = cli_runner.run_explore("t", "https://a.test", tmp_path / "t.json", 60, cli=cli)

    th = threading.Thread(target=go)
    th.start()
    for _ in range(100):
        if cli_runner.inflight_count():
            break
        time.sleep(0.05)
    assert cli_runner.terminate_all() == 1
    th.join(15)
    assert not th.is_alive()
    assert result["r"].exit_code != 0
