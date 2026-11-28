"""NAA bring-up, the builder's Refresh devices: the network listings the daemon offers after a rescan.

Each case runs against the fake 8088 daemon, whose rescan hook is where a powered-on NAA starts to be offered. What the
rescan puts back is the rescan bracket's own file; this one holds what the bring-up answers.
"""

from typing import Any

from hqptuner.core.checks import netchecks
from hqptuner.core.manager import ConnectionManager

KNOWN = ["S26/hw:CARD=Output,DEV=0", "S30/hw:CARD=Other,DEV=0"]
NAA = "S99/hw:CARD=Fresh,DEV=0"


async def test_the_listings_the_rescan_offers_come_back_in_the_daemons_order_as_it_names_them(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    http_daemon["_on_refresh"] = lambda: http_daemon["_net_endpoints"].append(NAA)
    brought = await netchecks.bring_up(http_manager)
    assert brought.answer == [netchecks.Listing(value=value, label=value) for value in [*KNOWN, NAA]]


async def test_a_rescan_that_offers_nothing_answers_an_empty_list_and_the_next_one_that_offers_one_answers_it(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    http_daemon["_on_refresh"] = http_daemon["_net_endpoints"].clear
    empty = (await netchecks.bring_up(http_manager)).answer
    http_daemon["_on_refresh"] = lambda: http_daemon["_net_endpoints"].append(NAA)
    offered = (await netchecks.bring_up(http_manager)).answer
    assert (empty, offered) == ([], [netchecks.Listing(value=NAA, label=NAA)])
