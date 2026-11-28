"""The network checks of the Station builder: NAA bring-up (Refresh devices) and the IPv6 check.

Bring-up rescans the daemon's devices and answers the network listings the refreshed ``/config`` form offers. The engine
is the enumeration authority, so each listing is as the daemon names it and in the order it offers them; an empty list
is an answer. Grouping listings by host is the frontend's.

Both checks run when tapped, whatever is playing: none is refused and none waits for idle.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.core.checks import rescanbracket

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from hqptuner.core.checks.rescanbracket import Rescanned
    from hqptuner.core.manager import ConnectionManager

#: The ``net_device`` field of ``/config``: the network listings are its options.
NET_DEVICE = "net_device"


@dataclass(frozen=True)
class Listing:
    """One device the daemon offers, as it names it: the value a station keeps and the label the daemon shows."""

    value: str
    label: str


def listings(mgr: ConnectionManager, field: str) -> list[Listing]:
    """Return the options the ``/config`` form offers for ``field`` now, in the daemon's order."""
    form = mgr.readings.config_form
    fields = form["fields"] if form else []
    return [
        Listing(value=option["value"], label=option["label"])
        for row in fields
        if row["name"] == field
        for option in row.get("options", [])
    ]


def offered(mgr: ConnectionManager, field: str) -> Awaitable[list[Listing]]:
    """Return an observation, for a bracket to await, of the options ``/config`` offers for ``field`` when it runs."""
    return asyncio.sleep(0, listings(mgr, field))


async def bring_up(mgr: ConnectionManager) -> Rescanned[list[Listing]]:
    """Rescan the daemon's devices and answer the network listings it then offers, beside the live put-back report."""
    return await rescanbracket.run(mgr, lambda: offered(mgr, NET_DEVICE))
