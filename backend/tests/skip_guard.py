"""Skip guard for CI (spec patrol-ci, Requirement 2.5-2.6).

In CI (PATROL_CI=1) a skipped test is a failure unless its reason is one of the
expected skips below. Without this, a runner with no node on the PATH would skip
every route test and still report green.
"""

from __future__ import annotations

from typing import Iterable, Mapping

ALLOWED_SKIP_PREFIXES: tuple[str, ...] = (
    # backend/tests/integration/test_live_fixtures.py: opt-in, needs a built TabQuest and a browser.
    "set TABQUEST_HOME and PATROL_E2E=1",
    # backend/tests/test_manifest.py: the Kiro Crew SDK is not on PyPI, so CI cannot install it.
    "kirocrew_client (AppManifest) is not installed",
)

_PYTEST_PREFIX = "Skipped: "


def normalise(reason: str) -> str:
    """Strip the 'Skipped: ' prefix pytest adds to importorskip/skip reasons."""
    return reason[len(_PYTEST_PREFIX):] if reason.startswith(_PYTEST_PREFIX) else reason


def unexpected_skips(reasons: Iterable[str], allowed: tuple[str, ...] = ALLOWED_SKIP_PREFIXES) -> list[str]:
    """Every reason, in order and with repeats, that starts with no allowed prefix."""
    return [r for r in reasons if not normalise(r).startswith(tuple(allowed))]


def guard_active(environ: Mapping[str, str]) -> bool:
    return environ.get("PATROL_CI") == "1"
