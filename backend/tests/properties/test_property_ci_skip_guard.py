"""patrol-ci Properties 1-3: the CI skip guard. Validates: patrol-ci 2.5, 2.6."""

from hypothesis import given, settings, strategies as st

from backend.tests import skip_guard as G

_prefixes = st.lists(st.text(min_size=1, max_size=12), max_size=4).map(tuple)
_reasons = st.lists(
    st.one_of(
        st.text(max_size=30),
        st.sampled_from(G.ALLOWED_SKIP_PREFIXES).flatmap(lambda p: st.text(max_size=20).map(lambda s: p + s)),
        st.sampled_from(G.ALLOWED_SKIP_PREFIXES).map(lambda p: "Skipped: " + p),
    ),
    max_size=12,
)


def _model(reasons, prefixes):
    return [r for r in reasons if not any(G.normalise(r).startswith(p) for p in prefixes)]


@settings(max_examples=200)
@given(_reasons, _prefixes)
def test_property_1_returns_exactly_the_disallowed_reasons(reasons, prefixes):
    assert G.unexpected_skips(reasons, prefixes) == _model(reasons, prefixes)


@settings(max_examples=200)
@given(_reasons)
def test_property_1_default_allowlist(reasons):
    assert G.unexpected_skips(reasons) == _model(reasons, G.ALLOWED_SKIP_PREFIXES)


_allowed_only = st.lists(
    st.tuples(st.sampled_from(G.ALLOWED_SKIP_PREFIXES), st.text(max_size=20), st.booleans()).map(
        lambda t: ("Skipped: " if t[2] else "") + t[0] + t[1]
    ),
    max_size=12,
)


@settings(max_examples=200)
@given(_allowed_only, st.text(max_size=30), st.integers(min_value=0))
def test_property_2_allowed_reasons_never_trip(allowed, extra, at):
    assert G.unexpected_skips(allowed) == []
    if any(G.normalise(extra).startswith(p) for p in G.ALLOWED_SKIP_PREFIXES):
        return
    mixed = list(allowed)
    mixed.insert(at % (len(mixed) + 1), extra)
    assert G.unexpected_skips(mixed) == [extra]


def test_property_2_the_real_needs_node_reason_trips():
    assert G.unexpected_skips(["node is not on PATH; the fake CLI cannot run"]) != []


@settings(max_examples=200)
@given(st.dictionaries(st.text(max_size=10), st.text(max_size=5)), st.one_of(st.none(), st.text(max_size=5)))
def test_property_3_active_only_for_patrol_ci_1(env, value):
    env = dict(env)
    env.pop("PATROL_CI", None)
    if value is not None:
        env["PATROL_CI"] = value
    assert G.guard_active(env) == (value == "1")
