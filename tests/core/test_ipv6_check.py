"""The IPv6 check of the Station builder: the daemon restarts with IPv6 on and the check keeps it only if the NAA stays.

Each case runs against the fake 8088 daemon, whose restore hook is where a restarted daemon offers the listings it
finds on the config it came up on. What a check owes every bracket (the restore, the readback) is the bracket's own
file; this one holds the verdict, and that the daemon is left on the IPv4 it started on whichever way it came out.
"""

from typing import Any

import pytest

from hqptuner.core.checks import netchecks
from hqptuner.core.manager import ConnectionManager

NAA = "S30/hw:CARD=Other,DEV=0"
OTHERS = ["S26/hw:CARD=Output,DEV=0"]


def daemon_that_lists_the_naa_under_ipv6(daemon: dict[str, Any], *, listed: bool) -> None:
    """A fake that came up on IPv4 and an ALSA backend, and offers the NAA on every restart but an IPv6 one when
    ``listed`` is false."""
    daemon["backend"] = "alsa"
    daemon["net_ipv6"] = False
    daemon["_adopts"] = {"net_ipv6": ("network", "ipv6"), "backend": ("output", "type")}

    def restarted() -> None:
        daemon["_net_endpoints"] = [*OTHERS, NAA] if listed or not daemon["net_ipv6"] else OTHERS

    daemon["_on_restore"] = restarted
    restarted()


@pytest.mark.parametrize("listed", [True, False])
async def test_the_ipv6_is_kept_when_the_naa_stays_listed_and_the_daemon_is_left_on_the_config_it_had(
    http_manager: ConnectionManager, http_daemon: dict[str, Any], *, listed: bool
) -> None:
    daemon_that_lists_the_naa_under_ipv6(http_daemon, listed=listed)
    checked = await netchecks.ipv6(http_manager, NAA)
    assert (checked.answer, checked.readback.restored, http_daemon["net_ipv6"], http_daemon["backend"]) == (
        listed,
        True,
        False,
        "alsa",
    )
