"""Property 37: the Setup_Script never changes a folder it refuses.

Validates: Requirements 39.5, 39.6 (spec .kiro/specs/tabquest-patrol/, issue #28).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from hypothesis import given
from hypothesis import strategies as s

from backend.tests import setup_script as h

st = h.load()

# Folder and file names that every OS accepts: a prefix keeps Windows device names
# (NUL, CON, COM1) and a leading dot (".git") out; no trailing dot or space.
name = s.text(alphabet="abcdefghijklmnopqrstuvwxyz0123456789-_ ", min_size=1, max_size=8).map(
    lambda t: "f-" + t.strip(" ") if t.strip(" ") else "f-x"
)
tree = s.dictionaries(
    keys=s.lists(name, min_size=1, max_size=3).map(tuple),
    values=s.binary(max_size=64),
    min_size=1,
    max_size=6,
)


def snapshot(root: Path) -> dict[str, bytes | None]:
    """Every path under root, with file bytes (None for a folder)."""
    return {
        p.relative_to(root).as_posix(): (p.read_bytes() if p.is_file() else None)
        for p in sorted(root.rglob("*"))
    }


def build(root: Path, files: dict[tuple[str, ...], bytes]) -> None:
    for parts, data in files.items():
        target = root.joinpath(*parts)
        # a name used both as a file and as a folder: the first writer wins
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(data)
        except (FileExistsError, NotADirectoryError):
            continue


@given(files=tree, as_file=s.booleans())
def test_property_37_refused_folder_is_unchanged(files, as_file):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if as_file:
            dest = root / "dest.bin"
            dest.write_bytes(next(iter(files.values())))
        else:
            dest = root / "dest"
            dest.mkdir()
            build(dest, files)
            if not any(dest.iterdir()):  # every write collided away; still not empty-safe
                (dest / "f-keep").write_bytes(b"x")
        before = snapshot(root)
        rec = h.Recorder()
        lines: list[str] = []
        code = st.main([str(dest)], run=rec, which=h.fake_which, out=lines.append, url="u", ref="a" * 40)
        assert code == 2, lines
        assert snapshot(root) == before
        # only the node version probe ran: no git, no pnpm, no step
        assert [c[0] for c in rec.calls] == [("node-path", "--version")]
        assert any("Nothing was changed." == line for line in lines)
