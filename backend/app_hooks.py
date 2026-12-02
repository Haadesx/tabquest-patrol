"""The three ``backend.hooks`` entries: ``routes``, ``on_startup``, ``on_shutdown``.

Signatures follow the installed reference apps: ``register_routes(ctx)`` is
synchronous and returns route records; the lifecycle hooks are ``async``.
"""

from __future__ import annotations

import logging
from typing import Any

from . import cli_runner, routes, storage

logger = logging.getLogger("kirocrew.app.tabquest-patrol")


def register_routes(ctx: Any) -> list[routes.Route]:
    """``hooks.routes``: the ``targets``, ``run``, ``report``, ``codegen``, ``draft-fix`` and ``state`` routes."""
    return routes.build_routes()


async def on_startup(ctx: Any) -> None:
    """Resolve and create the Storage_Dir. Starts no background work."""
    try:
        storage.bind(storage.resolve_storage_dir(ctx))
    except storage.StorageError as exc:
        health = getattr(ctx, "health", None)
        mark = getattr(health, "mark_degraded", None)
        if callable(mark):
            mark(f"tabquest-patrol has no storage directory: {exc.message}")
        logger.warning("tabquest-patrol: %s", exc)


async def on_shutdown(ctx: Any) -> None:
    """Terminate any TabQuest CLI process still running and release in-memory locks."""
    count = cli_runner.terminate_all()
    if count:
        logger.info("tabquest-patrol: terminated %d CLI process(es)", count)
    routes.reset_busy()

