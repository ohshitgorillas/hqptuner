"""When a refresh of the configuration lane's readings reaches a `GET /api/push` subscriber.

The feed here is the app's own, hand-wired on a manager that is never run and
holds an 8088 client on a fake daemon of its own: the manager's readings tell
the feed of every move, as the app wires them, and a case drives the lane's
forms refresh itself. Nothing paces the feed, so no keepalive can carry a
reading out and every event a subscriber holds was published by a reading.

Each case moves the 8088 daemon twice, one forms refresh after each move, so
each move has been read in full by a refresh before the next replaces it. The
subscriber's queue is then read for what the feed sent: a verdict the
refresh that read it did not publish would be gone by the time of the next.
"""

from __future__ import annotations

import contextlib
import json
from typing import TYPE_CHECKING, Any

import fake_http
from apps import closed_port, control_config
from sse import blocks_of, events
from virtual_clock import VirtualClock

from hqptuner.api import push
from hqptuner.api.push import PushFeed
from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.pending import PendingStore
from hqptuner.lanes.http import forms
from hqptuner.metadata import StaticMetadata

if TYPE_CHECKING:
    import asyncio
    from collections.abc import AsyncIterator, Sequence
    from pathlib import Path

    from sse import SseBlock


def _verdicts_pushed(blocks: Sequence[SseBlock]) -> list[object]:
    """The ``credentials_ok`` each ``health`` event carried, in the order they arrived."""
    verdicts: list[object] = []
    for health in events(blocks, "health"):
        body = json.loads(health.data)
        verdicts.append(body.get("credentials_ok") if isinstance(body, dict) else None)
    return verdicts


def _queued(queue: asyncio.Queue[str]) -> list[SseBlock]:
    """Every block a subscriber's queue holds, drained."""
    texts: list[str] = []
    while not queue.empty():
        texts.append(queue.get_nowait())
    return blocks_of("".join(texts))


@contextlib.asynccontextmanager
async def _lane(root: Path) -> AsyncIterator[tuple[ConnectionManager, dict[str, Any]]]:
    """A manager that is never run, holding an 8088 client on a fake daemon of its own, and that daemon's state, served
    and live: assigning a key moves the daemon. The manager and its client close on exit, then the fake."""
    serving = fake_http.spawn(fake_http.state())
    http = next(serving)
    client = HttpConfigClient("127.0.0.1", http["_port"], "u", "p")
    manager = ConnectionManager(control_config(closed_port(), root), client, VirtualClock())
    try:
        yield manager, http
    finally:
        await manager.aclose()
        await client.aclose()
        next(serving, None)


async def test_a_credential_verdict_reaches_the_subscriber_on_the_refresh_that_read_it(tmp_path: Path) -> None:
    async with _lane(tmp_path) as (manager, http):
        feed = PushFeed(push.sources(manager, StaticMetadata(manager.cfg.data_dir), PendingStore()))

        def publish() -> None:
            feed.publish()

        manager.readings.on_change = publish
        queue = feed.subscribe()
        for refuse in (True, False):
            http["_refuse_auth"] = refuse
            await forms.refresh(manager)
        assert False in _verdicts_pushed(_queued(queue))
