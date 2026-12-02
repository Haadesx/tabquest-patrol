from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 6: Diff classification matches set difference. Validates: 9.9, 9.10, 9.11."""
from collections import Counter


def _counts(findings):
    return Counter((f["kind"], f["container"], tuple(f["replay"])) for f in findings)


@settings(max_examples=200)
@given(S.finding_lists, S.finding_lists)
def test_diff_matches_multiset_difference(a, b):
    d = pc.diff_runs(S.run_from_findings(a), S.run_from_findings(b))
    ca, cb = _counts(a), _counts(b)
    got = {"new": Counter(), "fixed": Counter(), "unchanged": Counter()}
    for e in d["entries"]:
        f = e["finding"]
        got[e["status"]][(f["kind"], f["container"], tuple(f["replay"]))] += 1
    assert got["new"] == Counter({k: cb[k] - ca[k] for k in cb if cb[k] > ca[k]})
    assert got["fixed"] == Counter({k: ca[k] - cb[k] for k in ca if ca[k] > cb[k]})
    assert got["unchanged"] == Counter({k: min(ca[k], cb[k]) for k in ca if k in cb})
    keys = [e["key"] for e in d["entries"]]
    assert len(keys) == len(set(keys))

