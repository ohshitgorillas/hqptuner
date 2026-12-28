"""A preset keeps the output device the user prefers while HQPlayer plays to the one it put in its place.

The replacement is only what is running. A preset names a device by its id and its name together, so it is judged by
both. ``hqplayerd-mac-6.3.2-after.xml`` is the replacement: device 110 for the configured 114.
"""

from collections.abc import Awaitable

import pytest
from fake_mac_http import BEFORE_XML
from mac_devices import IPHONE, OWN, SPEAKERS, SWAPPED, TEAMS, on, with_device
from mac_pages import PAGE_WITHOUT_69, without_device
from mac_preset_rig import armed, preset_attributes, preset_device
from mac_rig import MacRig, StartMac, saved

from hqptuner.presets import presetlane

#: Another device of the page's list, as the daemon saves it once picked.
PICKED = with_device(TEAMS, SWAPPED)
PAGE_WITHOUT_110 = without_device(IPHONE)
#: The replacement replaced in its turn.
SPEAKERS_IN_USE = with_device(SPEAKERS, SWAPPED)


async def autosaving(start: Awaitable[MacRig]) -> MacRig:
    """The rig with the preset ``Lounge`` active and auto-save on."""
    mac = await start
    armed(mac.manager.presetops.store, "Lounge", {"Lounge": mac.daemon.config_file.read_bytes()})
    return mac


async def apply(mac: MacRig, **staged: str) -> None:
    """Apply ``staged`` with nothing live carried, and auto-save after it."""
    mac.manager.readings.state = None
    await mac.manager.applyops.apply({}, staged)
    mac.manager.readings.state = None
    await presetlane.autosave(mac.manager)


async def test_mac_preset_device_stays_the_preferred_one_after_the_apply_that_lost_it(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    assert preset_device(mac.manager) == OWN


async def test_mac_preset_device_stays_while_the_applied_setting_is_saved(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    assert preset_attributes(mac.manager, "engine", "quick_pause") == ("1",)


async def test_mac_preset_device_stays_the_preferred_one_after_an_engine_apply_lost_it(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(saved(SWAPPED, multicore="1")))
    await mac.manager.applyops.apply_engine({"multicore": "1"})
    await presetlane.autosave(mac.manager)
    assert preset_device(mac.manager) == OWN


async def test_mac_preset_device_stays_the_preferred_one_after_hqptuner_restarts(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    restarted = await mac.restart()
    await presetlane.autosave(restarted)
    assert preset_device(restarted) == OWN


async def test_mac_preset_device_stays_the_preferred_one_in_a_preset_saved_by_name(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED)
    await mac.manager.applyops.apply({}, {"quick_pause": "1"})
    await mac.manager.presetops.save_preset("Lounge")
    assert preset_device(mac.manager) == OWN


@pytest.mark.parametrize(
    "later",
    [SWAPPED, SPEAKERS_IN_USE, saved(SWAPPED, device="121")],
    ids=["the replacement kept", "the replacement replaced", "the replacement under another id"],
)
async def test_mac_preset_device_stays_the_preferred_one_through_the_next_apply(
    start_mac: StartMac, later: bytes
) -> None:
    mac = await autosaving(start_mac(SWAPPED, later, page_after=PAGE_WITHOUT_110))
    await apply(mac, quick_pause="1")
    await apply(mac, quick_pause="1")
    assert preset_device(mac.manager) == OWN


@pytest.mark.parametrize(
    "last", [SPEAKERS_IN_USE, SWAPPED], ids=["replaced on every pass", "replaced on the first pass only"]
)
async def test_mac_preset_device_stays_the_preferred_one_when_its_replacement_is_lost_in_an_apply_of_several_passes(
    start_mac: StartMac, last: bytes
) -> None:
    # the short buffer never lands, which is what makes the second apply take more than one pass
    mac = await autosaving(start_mac(SWAPPED, SPEAKERS_IN_USE, last, page_after=PAGE_WITHOUT_110))
    await apply(mac, quick_pause="1")
    await apply(mac, short_buffer="1")
    assert preset_device(mac.manager) == OWN


@pytest.mark.parametrize(
    ("picked", "written", "kept"),
    [("69", PICKED, TEAMS), ("110", SWAPPED, IPHONE)],
    ids=["another device", "the replacement itself"],
)
async def test_mac_preset_device_becomes_the_one_the_user_then_picks(
    start_mac: StartMac, picked: str, written: bytes, kept: tuple[str, str]
) -> None:
    mac = await autosaving(start_mac(SWAPPED, written))
    await apply(mac, quick_pause="1")
    await apply(mac, coreaudio_device=picked)
    assert preset_device(mac.manager) == kept


async def test_mac_preset_device_becomes_the_one_picked_outside_hqptuner(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    mac.daemon.config_file.write_bytes(PICKED)
    await presetlane.autosave(mac.manager)
    assert preset_device(mac.manager) == TEAMS


async def test_mac_preset_device_is_the_one_picked_when_that_one_is_replaced(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED, page_after=PAGE_WITHOUT_69))
    await apply(mac, coreaudio_device="69")
    assert preset_device(mac.manager) == TEAMS


@pytest.mark.parametrize(
    ("staged", "written", "kept"),
    [
        ({"short_buffer": "1"}, SWAPPED, OWN),
        ({"short_buffer": "1", "coreaudio_device": "69"}, SWAPPED, OWN),
        ({"short_buffer": "1", "coreaudio_device": "69"}, PICKED, TEAMS),
    ],
    ids=["replaced", "picked and replaced", "picked and in use"],
)
async def test_mac_preset_device_after_a_failed_apply_is_replaced_only_by_a_pick_that_landed(
    start_mac: StartMac, staged: dict[str, str], written: bytes, kept: tuple[str, str]
) -> None:
    mac = await autosaving(start_mac(written, page_after=PAGE_WITHOUT_69))
    await apply(mac, **staged)
    assert preset_device(mac.manager) == kept


@pytest.mark.parametrize("left", [("den", "hw:1,0"), ("", "")], ids=["replaced", "left blank"])
async def test_mac_preset_device_of_the_network_backend_keeps_its_address_and_device(
    start_mac: StartMac, left: tuple[str, str]
) -> None:
    address, name = left
    written = SWAPPED.replace(
        b'address="" any_dsd="0" dac_bits="0" device=""',
        f'address="{address}" any_dsd="0" dac_bits="0" device="{name}"'.encode(),
    )
    mac = await autosaving(start_mac(on("network", written), before=on("network", BEFORE_XML)))
    await apply(mac, quick_pause="1")
    assert preset_attributes(mac.manager, "network", "address", "device") == ("default", "hw:0,0")
