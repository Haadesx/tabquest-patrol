"""The three ``backend.hooks`` entries: ``routes``, ``on_startup``, ``on_shutdown``.

Signatures follow the installed reference apps: ``register_routes(ctx)`` is
synchronous and returns route records; the lifecycle hooks are ``async``.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from . import cli_runner, routes, storage

logger = logging.getLogger("kirocrew.app.tabquest-patrol")

#: Seconds between two Relay passes over the Outbox (Requirement 24.2: within 10 s).
RELAY_INTERVAL_S = 5.0
_relay_task: "asyncio.Task[None] | None" = None


async def relay_loop(notifier: routes.Notifier, interval: float = RELAY_INTERVAL_S) -> None:
    """Deliver Outbox messages until cancelled (v1.3, Requirement 24).

    The Patrol MCP server runs outside the gateway and cannot reach ``state.notify``;
    it queues messages in the Outbox. This task, in the gateway, delivers them with
    the same call the ``run`` route makes.
    """
    while True:
        try:
            await asyncio.to_thread(routes.drain_outbox, notifier)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - one failed pass never stops the Relay
            logger.warning("tabquest-patrol: outbox relay pass failed: %s", type(exc).__name__)
        await asyncio.sleep(interval)


def register_routes(ctx: Any) -> list[routes.Route]:
    """``hooks.routes``: the ``targets``, ``run``, ``report``, ``codegen``, ``draft-fix`` and ``state`` routes."""
    return routes.build_routes()


async def on_startup(ctx: Any) -> None:
    """Resolve and create the Storage_Dir, then start the Outbox Relay.

    The Relay needs the gateway state's ``notify``, reached through ``ctx.http_app``
    as issue-radar's ``on_startup`` reaches it for its watcher. Without it the Relay
    does not start and queued messages wait in the Outbox.
    """
    global _relay_task
    try:
        storage.bind(storage.resolve_storage_dir(ctx))
    except storage.StorageError as exc:
        health = getattr(ctx, "health", None)
        mark = getattr(health, "mark_degraded", None)
        if callable(mark):
            mark(f"tabquest-patrol has no storage directory: {exc.message}")
        logger.warning("tabquest-patrol: %s", exc)
        return
    notifier = routes.gateway_notifier(None, ctx)
    if notifier is None:
        logger.warning("tabquest-patrol: no gateway notify; agent-run notifications stay in the outbox")
        return
    if _relay_task is None or _relay_task.done():
        _relay_task = asyncio.get_running_loop().create_task(relay_loop(notifier))


async def on_shutdown(ctx: Any) -> None:
    """Stop the Relay, terminate any TabQuest CLI process still running and release locks."""
    global _relay_task
    task, _relay_task = _relay_task, None
    if task is not None:
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):  # noqa: BLE001 - stopping is all that matters
            pass
    count = cli_runner.terminate_all()
    if count:
        logger.info("tabquest-patrol: terminated %d CLI process(es)", count)
    routes.reset_busy()

