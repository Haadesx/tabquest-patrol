from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 25: A truncated later run has no fixed entries. Validates: 22.1, 22.2."""

_earlier = st.one_of(st.none(), S.usable_runs)


def _by_status(diff, status):
    return sorted(e["key"] for e in diff["entries"] if e["status"] == status)


@settings(max_examples=200)
@given(_earlier, S.truncated_runs)
def test_truncated_later_run_reports_unseen_not_fixed(earlier, later):
    plain = pc.diff_runs(earlier, later)
    rep = pc.report_diff(earlier, later)
    assert _by_status(rep, "fixed") == []
    assert _by_status(rep, "unseen") == _by_status(plain, "fixed")
    for status in ("new", "unchanged"):
        assert _by_status(rep, status) == _by_status(plain, status)
    assert len(rep["entries"]) == len(plain["entries"])


@settings(max_examples=200)
@given(_earlier, S.complete_runs)
def test_complete_later_run_report_equals_diff(earlier, later):
    assert pc.report_diff(earlier, later) == pc.diff_runs(earlier, later)
