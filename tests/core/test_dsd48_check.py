"""The 48k-family DSD check of the Station builder: whether the station's device announces a 48k-family DSD rate.

The verdict is standard arithmetic on the announced rates, so it is tested as a pure function; one run against the fake
8088 daemon shows the check puts the announcement it reads through it. What the announcement is read from, and that the
daemon is left on the config it had, is the Connection check's file.
"""

from typing import Any

import pytest
from conftest import ManagerFactory
from test_connection_check import STATION, daemon_that_announces, manager_of

from hqptuner.core.checks import limitchecks
from hqptuner.core.checks.limitchecks import Dsd48
from hqptuner.engine.devicecaps import DeviceCaps

DSD64_44 = 2822400
DSD128_44 = 5644800
DSD64_48 = 3072000
DSD128_48 = 6144000


def announcing(dsd_rates: list[int] | None) -> DeviceCaps | None:
    """A device that announced ``dsd_rates`` beside one PCM rate, or ``None`` for one that announced nothing."""
    return None if dsd_rates is None else DeviceCaps(device=STATION, pcm_rates=[44100], dsd_rates=dsd_rates)


@pytest.mark.parametrize(
    ("dsd_rates", "expected"),
    [
        ([DSD64_44, DSD128_44], Dsd48.NO),
        ([DSD64_44, DSD64_48], Dsd48.YES),
        ([DSD128_48], Dsd48.YES),
        ([], Dsd48.NO),
        (None, Dsd48.NOTHING),
    ],
    ids=["44.1k only", "both families", "48k family only", "no DSD announced", "announced nothing"],
)
def test_the_verdict_is_yes_when_a_dsd_rate_is_a_whole_multiple_of_48k_times_64(
    dsd_rates: list[int] | None, expected: Dsd48
) -> None:
    assert limitchecks.dsd48_verdict(announcing(dsd_rates)) == expected


async def test_the_check_answers_yes_for_a_device_that_announces_a_48k_family_dsd_rate(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]
) -> None:
    daemon_that_announces(http_daemon, STATION, ["44100/32/2 [pcm]", f"{DSD64_44}/1/2 [dsd]", f"{DSD64_48}/1/2 [dsd]"])
    checked = await limitchecks.dsd48(manager_of(http_manager_factory, http_daemon), "network", STATION)
    assert (checked.answer, checked.readback.restored) == (Dsd48.YES, True)
