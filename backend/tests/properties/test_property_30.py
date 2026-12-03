import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend import storage

"""Property 30: A lock has at most one holder. Validates: 25.1, 25.3."""

_ops = st.lists(st.tuples(st.sampled_from(["acquire", "release"]), st.integers(0, 2)), max_size=25)


@settings(max_examples=200)
@given(_ops)
def test_a_lock_has_at_most_one_holder(ops):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "locks" / "run-t-1.lock"
        handles = [storage.ProcessLock(path) for _ in range(3)]
        holder: int | None = None
        try:
            for op, i in ops:
                h = handles[i]
                if op == "acquire":
                    if h.held:
                        continue  # one handle never takes the lock twice
                    got = h.acquire(0)
                    assert got is (holder is None)
                    if got:
                        holder = i
                else:
                    h.release()
                    if holder == i:
                        holder = None
                assert sum(x.held for x in handles) == (0 if holder is None else 1)
        finally:
            for h in handles:
                h.release()
        # every handle released: the lock is free again
        last = storage.ProcessLock(path)
        assert last.acquire(0)
        last.release()
