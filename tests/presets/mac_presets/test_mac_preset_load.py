"""A preset loaded on a Mac daemon goes through its whole ``/config`` form, filled from the preset."""

import asyncio
import contextlib
from pathlib import Path

import pytest
from fake_mac_http import BEFORE_XML
from mac_preset_rig import holding, safety_copies
from mac_rig import MatrixSide, StartMac, saved

from hqptuner.conf.httpauth import HttpLaneDeclinedError
from hqptuner.conf.presetzip import NoWorkingConfigError
from hqptuner.lanes.http.restore import RestoreRefusedAfterAnswerError
from hqptuner.presets import presetlane

#: A preset apart from the running config in two settings.
LOUNGE = saved(BEFORE_XML, fft_size="4096", idle_time="0")
#: The network device blanked, as the daemon leaves one its page does not list.
BLANKED = saved(LOUNGE, address="").replace(b' device="hw:0,0"', b' device=""')
PAUSED = saved(BEFORE_XML, quick_pause="1")
UNSAID = LOUNGE.replace(b' quick_pause="0"', b"")


async def test_mac_preset_load_posts_the_config_form_once_and_no_restore(start_mac: StartMac) -> None:
    mac = await holding(start_mac(LOUNGE), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    assert [path for path in mac.daemon.paths() if not path.startswith("/config/profile/")] == ["/config"]


async def test_mac_preset_load_posts_the_config_form_when_the_running_config_is_the_preset(start_mac: StartMac) -> None:
    mac = await holding(start_mac(LOUNGE, before=LOUNGE), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    assert len(mac.daemon.bodies()) == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [("fft_size", "4096"), ("idle_time", "0"), ("auto_family", None), ("net_device", "default/hw:0,0")],
    ids=["one setting", "another", "a box every other write pins on", "the device it does not play through"],
)
async def test_mac_preset_load_posts_the_values_the_preset_holds(
    start_mac: StartMac, field: str, value: str | None
) -> None:
    mac = await holding(start_mac(LOUNGE, before=saved(BEFORE_XML, auto_family="1", address="den")), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    assert mac.daemon.bodies()[0].get(field) == value


async def test_mac_preset_load_leaves_out_a_filter_changed_live(start_mac: StartMac) -> None:
    mac = await holding(start_mac(LOUNGE, matrix=MatrixSide(keeps_live=True)), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    body = mac.daemon.bodies()[0]
    assert [body[name] for name in ("mode", "filter", "filter1x", "dither")] == ["sdm", "67", "67", "5"]


async def test_mac_preset_load_leaves_out_a_box_the_preset_says_nothing_about(start_mac: StartMac) -> None:
    mac = await holding(start_mac(UNSAID, before=PAUSED), Lounge=UNSAID)
    await presetlane.load(mac.manager, "Lounge")
    assert "quick_pause" not in mac.daemon.bodies()[0]


@pytest.mark.parametrize(
    ("preset", "written", "active"),
    [
        (LOUNGE, LOUNGE, "Lounge"),
        (LOUNGE, BEFORE_XML, None),
        (LOUNGE, saved(BEFORE_XML, fft_size="4096"), None),
        (UNSAID, saved(LOUNGE, quick_pause="1"), None),
        (LOUNGE, BLANKED, "Lounge"),
        (LOUNGE.replace(b"<coreaudio ", b'<alsa device="hw:1,0"/><coreaudio '), LOUNGE, "Lounge"),
        (LOUNGE.replace(b'<fixed volume="-3"/>', b'<fixed volume="-9"/>'), LOUNGE, "Lounge"),
    ],
    ids=[
        "every value",
        "none of its values",
        "one value of two",
        "a box it leaves out still on",
        "the device it does not play through blanked",
        "a backend the page does not have",
        "another level for the fixed volume that is off",
    ],
)
async def test_mac_preset_load_makes_the_preset_active_only_when_the_file_holds_what_it_plays(
    start_mac: StartMac, preset: bytes, written: bytes, active: str | None
) -> None:
    mac = await holding(start_mac(written), active="Attic", Attic=BEFORE_XML, Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    assert mac.manager.presetops.store.active == active


async def test_mac_preset_load_leaves_no_preset_active_while_the_file_does_not_hold_it_yet(start_mac: StartMac) -> None:
    mac = await holding(start_mac(BEFORE_XML), active="Attic", Attic=BEFORE_XML, Lounge=LOUNGE)

    async def rewrite_late() -> str | None:
        await mac.manager.clock.sleep(mac.manager.alarm_threshold / 2)
        active = mac.manager.presetops.store.active
        mac.daemon.config_file.write_bytes(LOUNGE)
        return active

    late = asyncio.create_task(rewrite_late())
    await presetlane.load(mac.manager, "Lounge")
    assert (await late, mac.manager.presetops.store.active) == (None, "Lounge")


async def test_mac_preset_load_that_does_not_land_leaves_the_preset_active_before_it_as_stored(
    start_mac: StartMac,
) -> None:
    mac = await holding(start_mac(saved(BEFORE_XML, fft_size="4096")), active="Attic", Attic=PAUSED, Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    await presetlane.autosave(mac.manager)
    assert mac.manager.presetops.store.read("Attic") == PAUSED


@pytest.mark.parametrize("before", [None, b""], ids=["missing", "empty"])
async def test_mac_preset_load_without_a_running_config_changes_nothing(
    start_mac: StartMac, before: bytes | None
) -> None:
    mac = await holding(start_mac(LOUNGE, before=before), active="Attic", Attic=PAUSED, Lounge=LOUNGE)
    with contextlib.suppress(NoWorkingConfigError):
        await presetlane.load(mac.manager, "Lounge")
    assert (mac.daemon.paths(), mac.manager.presetops.store.active) == ([], "Attic")


async def test_mac_preset_load_on_a_refused_password_changes_nothing(start_mac: StartMac) -> None:
    mac = await holding(start_mac(LOUNGE), active="Attic", Attic=PAUSED, Lounge=LOUNGE)
    mac.manager.readings.credentials_ok = False
    with contextlib.suppress(HttpLaneDeclinedError):
        await presetlane.load(mac.manager, "Lounge")
    assert (mac.daemon.paths(), mac.manager.presetops.store.active) == ([], "Attic")


async def test_mac_preset_load_the_daemon_drops_after_a_post_leaves_no_preset_active(start_mac: StartMac) -> None:
    mac = await holding(start_mac(BEFORE_XML), active="Attic", Attic=PAUSED, Lounge=LOUNGE)
    mac.daemon.refusals = [401] * 99
    with contextlib.suppress(RestoreRefusedAfterAnswerError):
        await presetlane.load(mac.manager, "Lounge")
    assert (len(mac.daemon.bodies()), mac.manager.presetops.store.active) == (1, None)


async def test_mac_preset_load_that_does_not_land_sends_none_of_the_staged_edits(start_mac: StartMac) -> None:
    mac = await holding(start_mac(BEFORE_XML), Lounge=LOUNGE)
    await mac.manager.applyops.apply({}, {"title": "Den"}, "Lounge")
    assert {body["title"] for body in mac.daemon.bodies()} == {"HQPlayerEmbedded"}


async def test_mac_preset_load_writes_one_safety_copy(start_mac: StartMac, tmp_path: Path) -> None:
    mac = await holding(start_mac(BEFORE_XML), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    assert safety_copies(tmp_path) == 1
