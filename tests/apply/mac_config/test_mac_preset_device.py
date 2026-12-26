"""A preset keeps the output device the user prefers while HQPlayer plays to the one it put in its place.

The replacement is only what is running. A preset names a device by its id and its name together, so it is judged by
both. ``hqplayerd-mac-6.3.2-after.xml`` is the replacement: device 110 for the configured 114.
"""

import re
from collections.abc import Awaitable

import pytest
from fake_mac_http import AFTER_XML, BEFORE_XML, CONFIG_PAGE

from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane
from mac_config.conftest import MacRig, StartMac, saved

SWAPPED = saved(AFTER_XML, auto_family="1")
#: Another device of the page's list, as the daemon saves it once picked.
PICKED = saved(SWAPPED, device="69", dev_name="Microsoft Teams Audio")
#: Two devices by id and name, as the preset's ``coreaudio`` element says them.
SHANLING = ("114", "Shanling M8 ")
IPHONE = ("110", "iPhone Microphone")
TEAMS = ("69", "Microsoft Teams Audio")
PAGE_WITHOUT_69 = CONFIG_PAGE.replace('<option value="69">Microsoft Teams Audio</option>', "")
PAGE_WITHOUT_110 = CONFIG_PAGE.replace('<option value="110">iPhone Microphone</option>', "")
#: The replacement replaced in its turn.
SPEAKERS = saved(SWAPPED, device="83", dev_name="MacBook Pro Speakers")


def on_network(xml: bytes) -> bytes:
    """``xml`` playing through the network backend."""
    return xml.replace(b'<output type="coreaudio"/>', b'<output type="network"/>')


def attributes(manager: ConnectionManager, element: str, *names: str) -> tuple[str | None, ...]:
    """The named attributes of one element of the preset ``Lounge`` as stored."""
    tag = re.search(rf"<{element} [^>]*>", manager.presetops.store.read("Lounge").decode())
    found = dict(re.findall(r'(\w+)="([^"]*)"', tag.group(0) if tag else ""))
    return tuple(found.get(name) for name in names)


def device(manager: ConnectionManager) -> tuple[str | None, ...]:
    """The ``coreaudio`` device the preset ``Lounge`` names."""
    return attributes(manager, "coreaudio", "device", "dev_name")


async def autosaving(start: Awaitable[MacRig]) -> MacRig:
    """The rig with the preset ``Lounge`` active and auto-save on."""
    mac = await start
    store = mac.manager.presetops.store
    store.save("Lounge", mac.daemon.config_file.read_bytes())
    store.set_active("Lounge")
    store.set_autosave(enabled=True)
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
    assert device(mac.manager) == SHANLING


async def test_mac_preset_device_stays_while_the_applied_setting_is_saved(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    assert attributes(mac.manager, "engine", "quick_pause") == ("1",)


async def test_mac_preset_device_stays_the_preferred_one_after_an_engine_apply_lost_it(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(saved(SWAPPED, multicore="1")))
    await mac.manager.applyops.apply_engine({"multicore": "1"})
    await presetlane.autosave(mac.manager)
    assert device(mac.manager) == SHANLING


async def test_mac_preset_device_stays_the_preferred_one_after_hqptuner_restarts(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    restarted = await mac.restart()
    await presetlane.autosave(restarted)
    assert device(restarted) == SHANLING


async def test_mac_preset_device_stays_the_preferred_one_in_a_preset_saved_by_name(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED)
    await mac.manager.applyops.apply({}, {"quick_pause": "1"})
    await mac.manager.presetops.save_preset("Lounge")
    assert device(mac.manager) == SHANLING


@pytest.mark.parametrize(
    "later",
    [SWAPPED, SPEAKERS, saved(SWAPPED, device="121")],
    ids=["the replacement kept", "the replacement replaced", "the replacement under another id"],
)
async def test_mac_preset_device_stays_the_preferred_one_through_the_next_apply(
    start_mac: StartMac, later: bytes
) -> None:
    mac = await autosaving(start_mac(SWAPPED, later, page_after=PAGE_WITHOUT_110))
    await apply(mac, quick_pause="1")
    await apply(mac, quick_pause="1")
    assert device(mac.manager) == SHANLING


@pytest.mark.parametrize("last", [SPEAKERS, SWAPPED], ids=["replaced on every pass", "replaced on the first pass only"])
async def test_mac_preset_device_stays_the_preferred_one_when_its_replacement_is_lost_in_an_apply_of_several_passes(
    start_mac: StartMac, last: bytes
) -> None:
    # the short buffer never lands, which is what makes the second apply take more than one pass
    mac = await autosaving(start_mac(SWAPPED, SPEAKERS, last, page_after=PAGE_WITHOUT_110))
    await apply(mac, quick_pause="1")
    await apply(mac, short_buffer="1")
    assert device(mac.manager) == SHANLING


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
    assert device(mac.manager) == kept


async def test_mac_preset_device_becomes_the_one_picked_outside_hqptuner(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED))
    await apply(mac, quick_pause="1")
    mac.daemon.config_file.write_bytes(PICKED)
    await presetlane.autosave(mac.manager)
    assert device(mac.manager) == TEAMS


async def test_mac_preset_device_is_the_one_picked_when_that_one_is_replaced(start_mac: StartMac) -> None:
    mac = await autosaving(start_mac(SWAPPED, page_after=PAGE_WITHOUT_69))
    await apply(mac, coreaudio_device="69")
    assert device(mac.manager) == TEAMS


@pytest.mark.parametrize(
    ("staged", "written", "kept"),
    [
        ({"short_buffer": "1"}, SWAPPED, SHANLING),
        ({"short_buffer": "1", "coreaudio_device": "69"}, SWAPPED, SHANLING),
        ({"short_buffer": "1", "coreaudio_device": "69"}, PICKED, TEAMS),
    ],
    ids=["replaced", "picked and replaced", "picked and in use"],
)
async def test_mac_preset_device_after_a_failed_apply_is_replaced_only_by_a_pick_that_landed(
    start_mac: StartMac, staged: dict[str, str], written: bytes, kept: tuple[str, str]
) -> None:
    mac = await autosaving(start_mac(written, page_after=PAGE_WITHOUT_69))
    await apply(mac, **staged)
    assert device(mac.manager) == kept


@pytest.mark.parametrize("left", [("den", "hw:1,0"), ("", "")], ids=["replaced", "left blank"])
async def test_mac_preset_device_of_the_network_backend_keeps_its_address_and_device(
    start_mac: StartMac, left: tuple[str, str]
) -> None:
    address, name = left
    written = SWAPPED.replace(
        b'address="" any_dsd="0" dac_bits="0" device=""',
        f'address="{address}" any_dsd="0" dac_bits="0" device="{name}"'.encode(),
    )
    mac = await autosaving(start_mac(on_network(written), before=on_network(BEFORE_XML)))
    await apply(mac, quick_pause="1")
    assert attributes(mac.manager, "network", "address", "device") == ("default", "hw:0,0")
