"""The Connection check of the Station builder: the limits the station's device announces on connecting to it.

Each case runs against the fake 8088 daemon. Its restore hook is where a restarted daemon writes the announcement of
the device it opened into the log it serves, the way hqplayerd does on every endpoint connect. What a check owes every
bracket (the restore, the readback) is the bracket's own file; this one holds what the check answers from the log, and
that the daemon is left on the backend and device it ran before.
"""

from typing import Any

import pytest
from conftest import ManagerFactory
from test_check_bracket import daemon_that_reads_the_naa_pair

from hqptuner.core import engineread
from hqptuner.core.checks import limitchecks
from hqptuner.core.manager import ConnectionManager
from hqptuner.engine.devicecaps import DeviceCaps

STATION = "S30/hw:CARD=Other,DEV=0"
OTHER = "S26/hw:CARD=Output,DEV=0"
FORMATS = ["44100/32/2 [pcm]", "192000/32/2 [pcm]", "2822400/1/2 [dsd]", "3072000/1/2 [dsd]"]
BEFORE_DEVICE = "hw:CARD=NVidia,DEV=3"
ANNOUNCED = DeviceCaps(device=STATION, pcm_rates=[44100, 192000], dsd_rates=[2822400, 3072000])


def announcement(device: str, formats: list[str]) -> str:
    """One device-open block as hqplayerd writes it: the endpoint/device line, then one line per accepted format."""
    endpoint, _, name = device.partition("/")
    head = f"2026/08/01 02:03:37 NAA output endpoint '{endpoint}' : '{name}'\n"
    return head + "".join(f"2026/08/01 02:03:38 NAA output network format: {f}\n" for f in formats)


def daemon_that_announces(daemon: dict[str, Any], opens: str | None, formats: list[str] = FORMATS) -> None:
    """A fake that came up on the ALSA backend, its network device ``OTHER``, with an old announcement in its log.

    Restarted on the network backend it writes the announcement of ``opens`` (nothing when ``None``) into the log.
    """
    daemon["backend"] = "alsa"
    daemon["alsa_device"] = BEFORE_DEVICE
    daemon["net_device"] = OTHER
    daemon["_adopts"] = {"backend": ("output", "type"), "alsa_device": ("alsa", "device")}
    daemon["_log"] = announcement(OTHER, formats)

    def restarted() -> None:
        if daemon["backend"] == "network" and opens is not None:
            daemon["_log"] += announcement(opens, formats)

    daemon_that_reads_the_naa_pair(daemon, restarted)


def manager_of(factory: ManagerFactory, daemon: dict[str, Any]) -> ConnectionManager:
    """A manager whose log reader and config client both reach the fake."""
    return factory(daemon, hqp_host="127.0.0.1", hqp_http_port=daemon["_port"])


BEFORE = ("alsa", BEFORE_DEVICE, OTHER)


def daemon_config(daemon: dict[str, Any]) -> tuple[str, str, str]:
    """The backend, ALSA device and network device the fake daemon runs now."""
    return daemon["backend"], daemon["alsa_device"], daemon["net_device"]


async def test_the_announced_rates_are_answered_and_the_daemon_is_left_on_the_config_it_had(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]
) -> None:
    daemon_that_announces(http_daemon, STATION)
    mgr = manager_of(http_manager_factory, http_daemon)
    checked = await limitchecks.connection(mgr, "network", STATION)
    assert (checked.answer, checked.readback.restored, daemon_config(http_daemon)) == (ANNOUNCED, True, BEFORE)


async def test_a_log_held_before_the_check_does_not_stand_for_the_log_after_it(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]
) -> None:
    daemon_that_announces(http_daemon, STATION)
    mgr = manager_of(http_manager_factory, http_daemon)
    await engineread.read_log_tail(mgr)  # holds the log as it is before the daemon connects to the station's device
    checked = await limitchecks.connection(mgr, "network", STATION)
    assert checked.answer == ANNOUNCED


@pytest.mark.parametrize("opens", [None, OTHER], ids=["no block for the device", "a block naming another device"])
async def test_a_device_that_announced_nothing_is_answered_as_nothing_and_the_daemon_is_left_as_it_was(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], opens: str | None
) -> None:
    daemon_that_announces(http_daemon, opens)
    mgr = manager_of(http_manager_factory, http_daemon)
    checked = await limitchecks.connection(mgr, "network", STATION)
    assert (checked.answer, checked.readback.restored, daemon_config(http_daemon)) == (None, True, BEFORE)


async def refusal(mgr: ConnectionManager, daemon: dict[str, Any], backend: str, device: str) -> tuple[Any, int]:
    """Run the check on a backend and device it cannot take; return the error it raised and the restores it sent."""
    try:
        await limitchecks.connection(mgr, backend, device)
    except limitchecks.DeviceNotCheckableError as exc:
        return type(exc), daemon.get("_restore_attempts", 0)
    return None, daemon.get("_restore_attempts", 0)


@pytest.mark.parametrize(
    ("backend", "device"),
    [
        ("network", "S30"),
        ("network", "/hw:CARD=Other,DEV=0"),
        ("network", "S30/"),
        ("combo", STATION),
        ("nothing", STATION),
        ("alsa", ""),
        ("alsa", 'hw:CARD=X" evil="1'),
        ("alsa", "hw:CARD=X><"),
    ],
    ids=[
        "network without a device",
        "network without an endpoint",
        "network with an empty device",
        "combo",
        "unknown backend",
        "empty device",
        "quote",
        "angle bracket",
    ],
)
async def test_a_backend_or_device_it_cannot_take_is_refused_before_the_daemon_is_touched(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], backend: str, device: str
) -> None:
    daemon_that_announces(http_daemon, STATION)
    mgr = manager_of(http_manager_factory, http_daemon)
    assert await refusal(mgr, http_daemon, backend, device) == (limitchecks.DeviceNotCheckableError, 0)
