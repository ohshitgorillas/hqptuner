"""The restore bracket a builder check runs inside: a changed running config, an observation, the config put back.

A check that needs the daemon on another config than the one it runs gets that config for as long as its observation
takes and no longer. Each case runs against the fake 8088 daemon, whose ``/backup`` serves the running config, whose
restore adopts what it is sent and whose state says what it runs now. What an observation concludes is the check's;
this file holds what the bracket owes every check: the probe is what the observation sees, the config it found is
what the daemon is left on, a disagreement on the way back is named field by field, and two checks never overlap.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import httpx
import pytest

from hqptuner.conf import engineconf, presetconf
from hqptuner.conf.presetconf import UnknownFieldError
from hqptuner.core.checks import checkbracket

if TYPE_CHECKING:
    from collections.abc import Callable

    from hqptuner.core.manager import ConnectionManager

BEFORE = "Opal"
ONE = "One"
TWO = "Two"
MOVED = "Moved"


async def title_seen(daemon: dict[str, Any]) -> str:
    """The title the fake daemon runs right now, as its own state holds it."""
    await asyncio.sleep(0)
    return str(daemon["title"])


class ObservationRaisedError(Exception):
    """The observation's own failure, to tell it from anything the bracket raises."""


async def test_the_observation_sees_the_probe_and_the_daemon_is_left_on_the_config_it_had(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    checked = await checkbracket.run(http_manager, {"title": ONE}, lambda: title_seen(http_daemon))
    assert (checked.answer, http_daemon["title"], checked.readback) == (
        ONE,
        BEFORE,
        checkbracket.Readback(restored=True, unrestored=[]),
    )


async def test_a_safety_backup_of_the_config_it_found_is_taken_before_anything_is_restored(
    http_manager: ConnectionManager,
) -> None:
    async def backup_on_disk() -> str:
        held = await asyncio.to_thread((http_manager.cfg.backup_dir / "pre-apply-settings.zip").read_bytes)
        return presetconf.read_config(engineconf.base_config_xml(held))["title"]

    checked = await checkbracket.run(http_manager, {"title": ONE}, backup_on_disk)
    assert checked.answer == BEFORE


async def test_an_observation_that_raises_still_leaves_the_daemon_on_the_config_it_had(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    async def fails() -> None:
        await title_seen(http_daemon)
        raise ObservationRaisedError

    with pytest.raises(ObservationRaisedError):
        await checkbracket.run(http_manager, {"title": ONE}, fails)
    assert http_daemon["title"] == BEFORE


async def test_a_probe_restore_that_fails_after_the_daemon_took_it_still_leaves_the_daemon_on_the_config_it_had(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    arrivals = 0

    def drops_the_first_answer() -> None:
        nonlocal arrivals
        arrivals += 1
        if arrivals == 1:  # the probe's restore: adopted, then the connection dies before the answer
            raise ConnectionAbortedError

    http_daemon["_on_restore"] = drops_the_first_answer
    with pytest.raises(httpx.HTTPError):
        await checkbracket.run(http_manager, {"title": ONE}, lambda: title_seen(http_daemon))
    assert http_daemon["title"] == BEFORE


async def test_a_failed_restore_back_does_not_hide_the_error_that_sent_it(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    async def fails_and_takes_the_backup_down() -> None:
        await asyncio.sleep(0)
        http_daemon["_fail_paths"] = ["/backup/settings.zip"]
        raise ObservationRaisedError

    with pytest.raises(ObservationRaisedError):
        await checkbracket.run(http_manager, {"title": ONE}, fails_and_takes_the_backup_down)


async def test_a_field_that_does_not_read_its_before_value_after_the_restore_back_is_named(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    async def daemon_drifts() -> str:
        seen = await title_seen(http_daemon)
        http_daemon["_restart_state"] = {"title": MOVED}  # every restart from here on comes up on this title
        return seen

    checked = await checkbracket.run(http_manager, {"title": ONE}, daemon_drifts)
    assert (checked.answer, checked.readback) == (ONE, checkbracket.Readback(restored=False, unrestored=["title"]))


async def test_two_checks_started_together_run_one_after_the_other_and_the_daemon_ends_on_the_original_config(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    first, second = await asyncio.gather(
        checkbracket.run(http_manager, {"title": ONE}, lambda: title_seen(http_daemon)),
        checkbracket.run(http_manager, {"title": TWO}, lambda: title_seen(http_daemon)),
    )
    assert (first.answer, second.answer, http_daemon["title"]) == (ONE, TWO, BEFORE)


NAA_BEFORE = "S26/hw:CARD=Output,DEV=0"
NAA_PROBE = "S30/hw:CARD=Other,DEV=0"
NAA_MOVED = "S99/hw:CARD=Moved,DEV=0"


def daemon_that_reads_the_naa_pair(daemon: dict[str, Any], then: Callable[[], None] = lambda: None) -> None:
    """A fake whose restart adopts the ``<network>`` address and device and runs the pair as ``net_device`` joined.

    ``then`` runs after each restart has taken the pair, for a test that has the restarted daemon do more.
    """
    daemon["_adopts"] = {
        **daemon["_adopts"],
        "_naa_address": ("network", "address"),
        "_naa_device": ("network", "device"),
    }

    def restarted() -> None:
        if "_naa_address" in daemon:
            daemon["net_device"] = f"{daemon['_naa_address']}/{daemon['_naa_device']}"
        then()

    daemon["_on_restore"] = restarted


async def net_device_seen(daemon: dict[str, Any]) -> str:
    """The network device the fake daemon runs right now, as its own state holds it."""
    await asyncio.sleep(0)
    return str(daemon["net_device"])


async def test_the_network_device_the_file_keeps_through_a_codec_is_probed_and_read_back(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    daemon_that_reads_the_naa_pair(http_daemon)
    checked = await checkbracket.run(http_manager, {"net_device": NAA_PROBE}, lambda: net_device_seen(http_daemon))
    assert (checked.answer, http_daemon["net_device"], checked.readback) == (
        NAA_PROBE,
        NAA_BEFORE,
        checkbracket.Readback(restored=True, unrestored=[]),
    )


async def test_a_network_device_that_does_not_read_its_before_value_after_the_restore_back_is_named(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    async def daemon_drifts() -> str:
        seen = await net_device_seen(http_daemon)
        http_daemon["_on_restore"] = lambda: http_daemon.update(net_device=NAA_MOVED)  # every restart now comes up here
        return seen

    daemon_that_reads_the_naa_pair(http_daemon)
    checked = await checkbracket.run(http_manager, {"net_device": NAA_PROBE}, daemon_drifts)
    assert (checked.answer, checked.readback) == (
        NAA_PROBE,
        checkbracket.Readback(restored=False, unrestored=["net_device"]),
    )


async def test_any_other_field_the_file_keeps_through_a_codec_is_refused_before_the_daemon_is_restored(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    with pytest.raises(UnknownFieldError):
        await checkbracket.run(http_manager, {"fixed_volume": "-6"}, lambda: title_seen(http_daemon))
    assert http_daemon.get("_restore_attempts", 0) == 0
