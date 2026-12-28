"""A preset loaded on a Mac daemon plays through the device it names, whatever id that device has by then.

A preset holds a device by its id and its name. The id may stand for another device by now, or for none, so the page's
list is searched by name. The captured page lists 110, 69, 83, 90 and 95, and not the 114 of the captured config.
"""

import asyncio
import re

import pytest
from fake_mac_http import BEFORE_XML, CONFIG_PAGE
from mac_devices import IPHONE, OWN, SHANLING, TEAMS, on, replaced_in, swap, with_device
from mac_pages import with_devices, with_net_device
from mac_preset_rig import holding, preset_device
from mac_rig import MacRig, StartMac, rewrite_late, saved

from hqptuner.lanes.http import macload
from hqptuner.presets import presetlane

SHANLING_AT_121 = '<option value="121">Shanling M8</option>'
SHANLING_AT_114 = '<option value="114">Shanling M8 </option>'


def devices_of(xml: bytes) -> list[tuple[str, str]]:
    """Each attribute of ``xml`` that says which device a backend plays to, with its value."""
    tags = re.findall(r"<(?:coreaudio|network) [^>]*>", xml.decode())
    return re.findall(r' (address|device|dev_name)="([^"]*)"', "".join(tags))


async def replaced(mac: MacRig, preset: bytes) -> object:
    """Send ``preset`` as the whole config and return the devices its report says HQPlayer replaced."""
    result = await macload.send_config(mac.manager, preset, posting=lambda: None)
    return replaced_in(result)


@pytest.mark.parametrize(
    ("preset", "page", "sent"),
    [
        (with_device(OWN, BEFORE_XML), with_devices(SHANLING_AT_121), "121"),
        (with_device(OWN, BEFORE_XML), with_devices(SHANLING_AT_121, SHANLING_AT_114), "114"),
        (with_device(TEAMS, BEFORE_XML), CONFIG_PAGE, "69"),
        (with_device((IPHONE[0], TEAMS[1]), BEFORE_XML), CONFIG_PAGE, "69"),
        (with_device(OWN, BEFORE_XML), CONFIG_PAGE, "114"),
        (with_device(("90", ""), BEFORE_XML), CONFIG_PAGE, "90"),
        (with_device(TEAMS, BEFORE_XML).replace(b' device="69"', b""), CONFIG_PAGE, "69"),
    ],
    ids=[
        "listed under another id",
        "listed twice, once under its own id",
        "listed under its own id",
        "its id given to another device",
        "not listed",
        "no name",
        "no id",
    ],
)
async def test_mac_preset_load_posts_the_id_the_page_lists_the_presets_device_under(
    start_mac: StartMac, preset: bytes, page: str, sent: str
) -> None:
    mac = await holding(start_mac(with_device((sent, ""), BEFORE_XML), page=page), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    assert mac.daemon.bodies()[0]["coreaudio_device"] == sent


@pytest.mark.parametrize(
    ("preset", "page", "written"),
    [
        (with_device(OWN, BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML)),
        (with_device(("69", "Gone DAC"), BEFORE_XML), CONFIG_PAGE, with_device(TEAMS, BEFORE_XML)),
        (with_device(("69", "Gone DAC"), BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML)),
        (with_device(OWN, BEFORE_XML), with_devices(SHANLING_AT_121), with_device(("121", "Shanling M8 "), BEFORE_XML)),
        (with_device(("", "Gone DAC"), BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML)),
    ],
    ids=[
        "gone, another in its place",
        "gone, its id given to another",
        "gone, its id given to another and a third in its place",
        "under another id",
        "gone, and no id",
    ],
)
async def test_mac_preset_load_lands_on_the_device_hqplayer_ends_up_on(
    start_mac: StartMac, preset: bytes, page: str, written: bytes
) -> None:
    mac = await holding(start_mac(written, page=page), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    assert mac.manager.presetops.store.active == "Lounge"


@pytest.mark.parametrize(
    ("preset", "page", "written"),
    [
        (with_device(OWN, BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML)),
        (with_device(("69", "Gone DAC"), BEFORE_XML), CONFIG_PAGE, with_device(TEAMS, BEFORE_XML)),
        (with_device(("69", "Gone DAC"), BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML)),
    ],
    ids=["another in its place", "its id given to another", "its id given to another and a third in its place"],
)
async def test_mac_preset_load_keeps_the_presets_own_device_in_it_through_an_auto_save(
    start_mac: StartMac, preset: bytes, page: str, written: bytes
) -> None:
    own = OWN if preset == with_device(OWN, BEFORE_XML) else ("69", "Gone DAC")
    mac = await holding(start_mac(written, page=page), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    await presetlane.autosave(mac.manager)
    assert preset_device(mac.manager) == own


@pytest.mark.parametrize(
    ("preset", "page", "written", "named"),
    [
        (with_device(OWN, BEFORE_XML), CONFIG_PAGE, with_device(IPHONE, BEFORE_XML), [SHANLING]),
        (
            with_device(("69", "Gone DAC"), BEFORE_XML),
            CONFIG_PAGE,
            with_device(TEAMS, BEFORE_XML),
            [swap("Gone DAC", TEAMS[1])],
        ),
        (
            with_device(("", "Gone DAC"), BEFORE_XML),
            CONFIG_PAGE,
            with_device(IPHONE, BEFORE_XML),
            [swap("Gone DAC", IPHONE[1])],
        ),
        (
            with_device(OWN, BEFORE_XML),
            with_devices(SHANLING_AT_121),
            with_device(("121", "Shanling M8 "), BEFORE_XML),
            [],
        ),
        (with_device(OWN, BEFORE_XML), CONFIG_PAGE, with_device(OWN, BEFORE_XML), []),
    ],
    ids=[
        "another in its place",
        "its id given to another",
        "gone, and no id",
        "listed under another id",
        "not listed and in use all the same",
    ],
)
async def test_mac_preset_load_names_the_presets_device_beside_another_in_use(
    start_mac: StartMac, preset: bytes, page: str, written: bytes, named: list[dict[str, str]]
) -> None:
    mac = await start_mac(written, page=page)
    assert await replaced(mac, preset) == named


async def test_mac_preset_load_names_the_device_in_use_by_a_file_the_daemon_has_rewritten(start_mac: StartMac) -> None:
    # the running file already holds the preset's gone device, id and name, so it says nothing of the post
    gone = with_device(("69", "Gone DAC"), BEFORE_XML)
    mac = await start_mac(gone, before=gone)
    late = asyncio.create_task(rewrite_late(mac, with_device(TEAMS, BEFORE_XML)))
    named = await replaced(mac, gone)
    await late
    assert named == [swap("Gone DAC", TEAMS[1])]


async def test_mac_preset_load_of_a_listed_device_ends_an_earlier_replacement(start_mac: StartMac) -> None:
    # Lounge first plays through the iPhone in place of its own device, then as Teams, and the iPhone is picked after it
    mac = await holding(
        start_mac(with_device(IPHONE, BEFORE_XML), with_device(TEAMS, BEFORE_XML)), Lounge=with_device(OWN, BEFORE_XML)
    )
    await presetlane.load(mac.manager, "Lounge")
    mac.manager.presetops.store.save("Lounge", with_device(TEAMS, BEFORE_XML))
    await presetlane.load(mac.manager, "Lounge")
    mac.daemon.config_file.write_bytes(with_device(IPHONE, BEFORE_XML))
    await presetlane.autosave(mac.manager)
    assert preset_device(mac.manager) == IPHONE


#: Two network outputs by address and device: the one the page lists, and one it does not.
STREAMER = ("S26", "hw:1,0")
GONE_STREAMER = ("S26", "hw:9,0")
LISTING_STREAMER = with_net_device('<option value="S26/hw:1,0">S26: Streamer</option>')


def config(backend: str, local: tuple[str, str], network: tuple[str, str]) -> bytes:
    """A config playing through ``backend``, with the device of each of the two set."""
    head, tag, tail = with_device(local, BEFORE_XML).partition(b"<network")
    xml = head + tag + saved(tail, address=network[0], device=network[1])
    return on(backend, xml)


@pytest.mark.parametrize(
    ("first", "first_written", "second", "second_written"),
    [
        (
            config("coreaudio", OWN, STREAMER),
            config("coreaudio", IPHONE, STREAMER),
            config("network", IPHONE, STREAMER),
            config("network", IPHONE, STREAMER),
        ),
        (
            config("network", TEAMS, GONE_STREAMER),
            config("network", TEAMS, STREAMER),
            config("coreaudio", TEAMS, STREAMER),
            config("coreaudio", TEAMS, STREAMER),
        ),
        (
            config("network", TEAMS, STREAMER),
            config("network", TEAMS, STREAMER),
            config("network", OWN, STREAMER),
            config("network", IPHONE, STREAMER),
        ),
        (
            config("coreaudio", TEAMS, STREAMER),
            config("coreaudio", TEAMS, STREAMER),
            config("coreaudio", TEAMS, GONE_STREAMER),
            config("coreaudio", TEAMS, ("", "")),
        ),
    ],
    ids=[
        "it names the CoreAudio device standing in for the last preset's",
        "it names the network device standing in for the last preset's",
        "HQPlayer replaced it",
        "HQPlayer dropped it",
    ],
)
async def test_mac_preset_keeps_the_device_of_the_backend_it_does_not_play_through_after_a_switch(
    start_mac: StartMac, first: bytes, first_written: bytes, second: bytes, second_written: bytes
) -> None:
    mac = await holding(start_mac(first_written, second_written, page=LISTING_STREAMER), Den=first, Lounge=second)
    await presetlane.load(mac.manager, "Den")
    await presetlane.load(mac.manager, "Lounge")
    await presetlane.autosave(mac.manager)
    assert devices_of(mac.manager.presetops.store.read("Lounge")) == devices_of(second)
