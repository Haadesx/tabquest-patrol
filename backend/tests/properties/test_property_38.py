"""Property 38: the displayed setup command reads back as its parts.

Validates: Requirement 40.2 (spec .kiro/specs/tabquest-patrol/, issue #28).
"""

from __future__ import annotations

import shlex

from hypothesis import given
from hypothesis import strategies as s

from backend import setup_hint

PS_QUOTES = "'\u2018\u2019\u201a\u201b"


def read_powershell(line: str) -> list[str]:
    """Read ``& 'a' 'b'`` with PowerShell's single-quote rules, written from the language
    spec rather than from setup_hint: inside single quotes nothing expands, and two quote
    characters in a row stand for one; any of the five quote characters opens and closes."""
    assert line.startswith("& "), line
    parts: list[str] = []
    i, n = 2, len(line)
    while i < n:
        assert line[i] in PS_QUOTES, (line, i)
        i += 1
        buf = []
        while True:
            assert i < n, ("unterminated", line)
            ch = line[i]
            if ch in PS_QUOTES:
                if i + 1 < n and line[i + 1] in PS_QUOTES:
                    buf.append(ch)
                    i += 2
                    continue
                i += 1
                break
            buf.append(ch)
            i += 1
        parts.append("".join(buf))
        if i < n:
            assert line[i] == " ", (line, i)
            i += 1
    return parts


part = s.text(
    alphabet=s.one_of(
        s.sampled_from(list(" '\"$`;&|()<>\\/:.-_~*?#%!{}[]=@^,") + list(PS_QUOTES) + ["\u00e9", "\u0939", "\u6587"]),
        s.characters(min_codepoint=0x30, max_codepoint=0x7A),
    ),
    min_size=1,
    max_size=24,
)


@given(parts=s.lists(part, min_size=3, max_size=3))
def test_property_38_command_reads_back(parts):
    posix = setup_hint.format_command(parts, windows=False)
    assert shlex.split(posix) == parts
    ps = setup_hint.format_command(parts, windows=True)
    assert read_powershell(ps) == parts
