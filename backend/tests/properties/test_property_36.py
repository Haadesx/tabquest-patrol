import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from backend import cli_runner

"""Property 36: Preflight messages contain no shell syntax. Validates: 38.1, 38.2."""

SHELL_SYNTAX = ("$", "&&", "%", "`")

# Folder names a user might really have: letters, digits, spaces, dots, dashes.
_name = st.text(alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters=" .-_"),
                min_size=1, max_size=20).map(str.strip).filter(lambda s: s not in ("", ".", ".."))
_case = st.sampled_from(["unset", "blank", "not-built", "node-missing"])
_blank = st.text(alphabet=" \t\n", max_size=5)


def _raise(case: str, name: str, blank: str, root: Path, monkeypatch: pytest.MonkeyPatch) -> cli_runner.CliError:
    home: str | None
    if case == "unset":
        home = None
    elif case == "blank":
        home = blank
    else:
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        if case == "node-missing":
            dist = folder / "packages" / "cli" / "dist"
            dist.mkdir(parents=True, exist_ok=True)
            (dist / "bin.js").write_text("// built\n", encoding="utf-8")
            monkeypatch.setattr(cli_runner.shutil, "which", lambda _: None)
        home = str(folder)
    with pytest.raises(cli_runner.CliError) as e:
        cli_runner.resolve_cli(home)
    return e.value


@settings(max_examples=200, deadline=None)
@given(_case, _name, _blank)
def test_preflight_messages_have_no_shell_syntax(case, name, blank):
    with tempfile.TemporaryDirectory() as tmp, pytest.MonkeyPatch.context() as mp:
        err = _raise(case, name, blank, Path(tmp), mp)
    for token in SHELL_SYNTAX:
        assert token not in err.message, (case, token, err.message)
    if case == "not-built":
        assert err.code == cli_runner.CliError.CLI_NOT_BUILT
        install = err.message.find("pnpm install --frozen-lockfile")
        build = err.message.find("pnpm build")
        assert install >= 0 and build > install, err.message
