import tempfile
from pathlib import Path

from hypothesis import given, settings, strategies as st

from backend import routes, storage

"""Property 31: The Relay delivers each queued message once, in order. Validates: 24.2, 24.3."""

_ops = st.lists(
    st.one_of(
        st.tuples(st.just("queue"), st.integers(1, 3)),
        st.tuples(st.just("drain"), st.lists(st.booleans(), max_size=6)),
    ),
    max_size=12,
)


@settings(max_examples=200)
@given(_ops)
def test_relay_delivers_each_message_once_in_order(ops):
    queued: list[str] = []
    delivered: list[str] = []
    with tempfile.TemporaryDirectory() as d:
        storage.bind(Path(d) / "data")
        try:
            for op, arg in ops:
                if op == "queue":
                    for _ in range(arg):
                        title = f"m{len(queued)}"
                        storage.queue_notification({"title": title, "body": "b", "meta": {"n": len(queued)}})
                        queued.append(title)
                    continue
                outcomes = list(arg)

                def notify(title, body, meta, outcomes=outcomes):
                    ok = outcomes.pop(0) if outcomes else True
                    if not ok:
                        raise RuntimeError("notify failed")
                    delivered.append(title)
                    return True

                def notifier(title, body, meta):
                    try:
                        return notify(title, body, meta)
                    except RuntimeError:
                        return False  # gateway_notifier turns a raising notify into False

                n = routes.drain_outbox(notifier)
                assert n >= 0
                # delivered so far is a prefix of queued, no duplicates
                assert delivered == queued[: len(delivered)]
                left = [note["title"] for _rel, note in storage.outbox_entries()]
                assert left == queued[len(delivered):]
            # a pass where every call succeeds empties the Outbox
            routes.drain_outbox(lambda t, b, m: delivered.append(t) or True)
            assert delivered == queued
            assert storage.outbox_entries() == []
        finally:
            storage.unbind()
