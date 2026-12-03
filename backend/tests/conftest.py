import os

from hypothesis import HealthCheck, settings

settings.register_profile(
    "patrol",
    max_examples=200,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
settings.load_profile("patrol")

from backend.tests import skip_guard  # noqa: E402
from backend.tests.route_helpers import configured, data_dir, home  # noqa: E402,F401  (shared fixtures)

_skip_reasons: list[str] = []


def pytest_runtest_logreport(report):
    if report.skipped:
        longrepr = report.longrepr
        _skip_reasons.append(str(longrepr[2]) if isinstance(longrepr, tuple) and len(longrepr) == 3 else str(longrepr))


def pytest_sessionfinish(session, exitstatus):
    """With PATROL_CI=1, an unexpected skip fails the run (spec patrol-ci, Requirement 2.5)."""
    if not skip_guard.guard_active(os.environ):
        return
    bad = skip_guard.unexpected_skips(_skip_reasons)
    if bad:
        print(f"\nPATROL_CI skip guard: {len(bad)} unexpected skip(s):")
        for reason in bad:
            print(f"  - {reason}")
        if session.exitstatus == 0:
            session.exitstatus = 1
