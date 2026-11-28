"""The network checks of the Station builder: NAA bring-up (Refresh devices) and the IPv6 check.

Bring-up rescans the daemon's devices and answers the network listings the refreshed ``/config`` form offers. The engine
is the enumeration authority, so each listing is as the daemon names it and in the order it offers them; an empty list
is an answer. Grouping listings by host is the frontend's.

The IPv6 check restarts the daemon with the network backend and IPv6 on, as the wizard says, and answers whether the
station's NAA is still among the listings the restarted daemon offers: kept (the builder writes IPv6 on) or not (the
builder keeps IPv4). The daemon's readme says only "Enable/disable IPv6 support", so no rescan stands in for the restart
(an assumption flagged in the plan). The restore bracket puts back the backend and ``net_ipv6`` it found and reads both
back, whichever way the verdict falls.

Both checks run when tapped, whatever is playing: none is refused and none waits for idle.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.core.checks import checkbracket, rescanbracket

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from hqptuner.core.checks.checkbracket import Checked
    from hqptuner.core.checks.rescanbracket import Rescanned
    from hqptuner.core.manager import ConnectionManager

#: The ``net_device`` field of ``/config``: the network listings are its options.
NET_DEVICE = "net_device"
#: The ``backend`` the IPv6 check runs the daemon on.
NETWORK_BACKEND = "network"
#: The ``net_ipv6`` value of the Discovery option ``+IPv6`` (``static/store/schema/options.js#DISCOVERY``).
IPV6_ON = "1"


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


async def ipv6(mgr: ConnectionManager, naa: str) -> Checked[bool]:
    """Restart the daemon on the network backend with IPv6 on and answer whether ``naa`` is still offered.

    ``True`` means the NAA stayed listed, so the builder writes IPv6 on. The daemon is left on the backend and the
    ``net_ipv6`` it ran before, and the readback beside the answer says so.
    """

    async def stays() -> bool:
        await mgr.refresh_http_forms()  # the listings are the restarted daemon's, not the form read before it
        return any(listing.value == naa for listing in await offered(mgr, NET_DEVICE))

    return await checkbracket.run(mgr, {"backend": NETWORK_BACKEND, "net_ipv6": IPV6_ON}, stays)
