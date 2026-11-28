"""The USB listings check of the Station builder: of two listings of one device, the one that went is the station's.

The verdict is a pure function of the two listings and what the daemon offers after the rescan, so it is cased on its
own; one run of the check against the fake 8088 daemon, whose rescan hook is where a listing disappears, shows the
rescan reaches it. Nothing about either listing is kept (the builder writes the verdict into its own copy).
"""

from typing import Any

import pytest

from hqptuner.core.checks import usbcheck
from hqptuner.core.manager import ConnectionManager

FIRST = "S26/hw:CARD=Output,DEV=0"
SECOND = "S30/hw:CARD=Other,DEV=0"
THIRD = "S31/hw:CARD=Third,DEV=0"


@pytest.mark.parametrize(
    ("offered", "expected"),
    [
        ([SECOND, THIRD], usbcheck.Station(device=FIRST)),
        ([FIRST, THIRD], usbcheck.Station(device=SECOND)),
        ([THIRD], usbcheck.Failed(reason=usbcheck.BOTH_GONE)),
        ([FIRST, SECOND, THIRD], usbcheck.Failed(reason=usbcheck.NEITHER_GONE)),
    ],
    ids=["first-gone", "second-gone", "both-gone", "neither-gone"],
)
def test_the_listing_that_went_is_the_stations_and_both_or_neither_gone_is_the_failure(
    offered: list[str], expected: usbcheck.Verdict
) -> None:
    assert usbcheck.verdict(FIRST, SECOND, offered) == expected


async def test_a_rescan_that_drops_one_listing_answers_that_listing(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    http_daemon["_on_refresh"] = lambda: http_daemon["_net_endpoints"].remove(SECOND)
    checked = await usbcheck.usb_listings(http_manager, "network", FIRST, SECOND)
    assert checked.answer == usbcheck.Station(device=SECOND)
