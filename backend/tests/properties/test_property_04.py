from hypothesis import given, settings, strategies as st

from backend import patrol_core as pc
from backend.tests import strategies as S

"""Property 4: Malformed trace is rejected, not summarised. Validates: 9.7."""


def _wrong_schema(t, junk):
    t["schema"] = "tabquest.trace/v" + junk + "x"


def _drop_findings(t, junk):
    del t["findings"]


def _bad_truncated(t, junk):
    t["stats"]["truncated"] = junk or "yes"


def _bad_kind(t, junk):
    t["findings"].append(
        {"kind": "k-" + junk, "container": None, "replay": [], "explanation": "e"}
    )


def _bad_replay(t, junk):
    t["findings"].append(
        {"kind": "trap", "container": None, "replay": ["Ctrl+" + junk], "explanation": "e"}
    )


MUTATIONS = [_wrong_schema, _drop_findings, _bad_truncated, _bad_kind, _bad_replay]


@settings(max_examples=200)
@given(S.valid_traces, st.sampled_from(MUTATIONS), st.text(max_size=5))
def test_malformed_trace_rejected(trace, mutate, junk):
    mutate(trace, junk)
    assert not pc.validate_trace(trace).ok
    r = pc.summarise(trace)
    assert not r.ok
    assert r.field

