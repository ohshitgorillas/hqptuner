"""A preset loaded on a Mac daemon plays through the device it names, whatever id that device has by then.

A preset holds a device by its id and its name. The id may stand for another device by now, or for none, so the page's
list is searched by name. The captured page lists 110, 69, 83, 90 and 95, and not the 114 of the captured config.
"""

import asyncio
import dataclasses
import re

import pytest
from fake_mac_http import BEFORE_XML, CONFIG_PAGE
from mac_preset_rig import holding
from mac_rig import MacRig, StartMac, saved

from hqptuner.lanes.http import macload
from hqptuner.presets import presetlane

#: The preset's own device, by id and name.
OWN = ("114", "Shanling M8 ")
TEAMS = ("69", "Microsoft Teams Audio")
IPHONE = ("110", "iPhone Microphone")
SHANLING_AT_121 = '<option value="121">Shanling M8</option>'
SHANLING_AT_114 = '<option value="114">Shanling M8 </option>'


def listing(*options: str) -> str:
    """The captured page with these devices ahead of its own."""
    return CONFIG_PAGE.replace('<option value="110">', "".join(options) + '<option value="110">')


def playing(device: tuple[str, str], xml: bytes = BEFORE_XML) -> bytes:
    """``xml`` with its ``coreaudio`` device set."""
    return saved(xml, device=device[0], dev_name=device[1])


def stored(mac: MacRig) -> tuple[str, str]:
    """The ``coreaudio`` device the preset ``Lounge`` names as stored."""
    tag = re.search(r"<coreaudio [^>]*>", mac.manager.presetops.store.read("Lounge").decode())
    found = dict(re.findall(r'(\w+)="([^"]*)"', tag.group(0) if tag else ""))
    return found.get("device", ""), found.get("dev_name", "")


def devices_of(xml: bytes) -> list[tuple[str, str]]:
    """Each attribute of ``xml`` that says which device a backend plays to, with its value."""
    tags = re.findall(r"<(?:coreaudio|network) [^>]*>", xml.decode())
    return re.findall(r' (address|device|dev_name)="([^"]*)"', "".join(tags))


async def replaced(mac: MacRig, preset: bytes) -> object:
    """Send ``preset`` as the whole config and return the devices its report says HQPlayer replaced."""
    result = await macload.send_config(mac.manager, preset, posting=lambda: None)
    return dataclasses.asdict(result).get("replaced")


def swap(wanted: str, in_use: str) -> dict[str, str]:
    """One replaced device as a report names it."""
    return {"field": "coreaudio_device", "wanted": wanted, "in_use": in_use}


@pytest.mark.parametrize(
    ("preset", "page", "sent"),
    [
        (playing(OWN), listing(SHANLING_AT_121), "121"),
        (playing(OWN), listing(SHANLING_AT_121, SHANLING_AT_114), "114"),
        (playing(TEAMS), CONFIG_PAGE, "69"),
        (playing(("110", "Microsoft Teams Audio")), CONFIG_PAGE, "69"),
        (playing(OWN), CONFIG_PAGE, "114"),
        (playing(("90", "")), CONFIG_PAGE, "90"),
        (playing(TEAMS).replace(b' device="69"', b""), CONFIG_PAGE, "69"),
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
    mac = await holding(start_mac(playing((sent, "")), page=page), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    assert mac.daemon.bodies()[0]["coreaudio_device"] == sent


@pytest.mark.parametrize(
    ("preset", "page", "written"),
    [
        (playing(OWN), CONFIG_PAGE, playing(IPHONE)),
        (playing(("69", "Gone DAC")), CONFIG_PAGE, playing(TEAMS)),
        (playing(("69", "Gone DAC")), CONFIG_PAGE, playing(IPHONE)),
        (playing(OWN), listing(SHANLING_AT_121), playing(("121", "Shanling M8 "))),
        (playing(("", "Gone DAC")), CONFIG_PAGE, playing(IPHONE)),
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
        (playing(OWN), CONFIG_PAGE, playing(IPHONE)),
        (playing(("69", "Gone DAC")), CONFIG_PAGE, playing(TEAMS)),
        (playing(("69", "Gone DAC")), CONFIG_PAGE, playing(IPHONE)),
    ],
    ids=["another in its place", "its id given to another", "its id given to another and a third in its place"],
)
async def test_mac_preset_load_keeps_the_presets_own_device_in_it_through_an_auto_save(
    start_mac: StartMac, preset: bytes, page: str, written: bytes
) -> None:
    own = OWN if preset == playing(OWN) else ("69", "Gone DAC")
    mac = await holding(start_mac(written, page=page), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    await presetlane.autosave(mac.manager)
    assert stored(mac) == own


@pytest.mark.parametrize(
    ("preset", "page", "written", "named"),
    [
        (playing(OWN), CONFIG_PAGE, playing(IPHONE), [swap("Shanling M8", IPHONE[1])]),
        (playing(("69", "Gone DAC")), CONFIG_PAGE, playing(TEAMS), [swap("Gone DAC", TEAMS[1])]),
        (playing(("", "Gone DAC")), CONFIG_PAGE, playing(IPHONE), [swap("Gone DAC", IPHONE[1])]),
        (playing(OWN), listing(SHANLING_AT_121), playing(("121", "Shanling M8 ")), []),
        (playing(OWN), CONFIG_PAGE, playing(OWN), []),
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
    gone = playing(("69", "Gone DAC"))
    mac = await start_mac(gone, before=gone)

    async def rewrite_late() -> None:
        await mac.manager.clock.sleep(mac.manager.alarm_threshold / 2)
        mac.daemon.config_file.write_bytes(playing(TEAMS))

    late = asyncio.create_task(rewrite_late())
    named = await replaced(mac, gone)
    await late
    assert named == [swap("Gone DAC", TEAMS[1])]


async def test_mac_preset_load_of_a_listed_device_ends_an_earlier_replacement(start_mac: StartMac) -> None:
    # Lounge first plays through the iPhone in place of its own device, then as Teams, and the iPhone is picked after it
    mac = await holding(start_mac(playing(IPHONE), playing(TEAMS)), Lounge=playing(OWN))
    await presetlane.load(mac.manager, "Lounge")
    mac.manager.presetops.store.save("Lounge", playing(TEAMS))
    await presetlane.load(mac.manager, "Lounge")
    mac.daemon.config_file.write_bytes(playing(IPHONE))
    await presetlane.autosave(mac.manager)
    assert stored(mac) == IPHONE


#: Two network outputs by address and device: the one the page lists, and one it does not.
STREAMER = ("S26", "hw:1,0")
GONE_STREAMER = ("S26", "hw:9,0")
LISTING_STREAMER = CONFIG_PAGE.replace(
    '<select name="net_device">', '<select name="net_device"><option value="S26/hw:1,0">S26: Streamer</option>'
)


def config(backend: str, local: tuple[str, str], network: tuple[str, str]) -> bytes:
    """A config playing through ``backend``, with the device of each of the two set."""
    head, tag, tail = playing(local).partition(b"<network")
    xml = head + tag + saved(tail, address=network[0], device=network[1])
    return xml.replace(b'type="coreaudio"', f'type="{backend}"'.encode())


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
