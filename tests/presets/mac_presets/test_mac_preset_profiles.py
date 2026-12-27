"""A preset on a Mac keeps the matrix profiles and the speaker settings the running file cannot answer for.

A load brings neither to the daemon, so the running file holds those of whatever ran before. The captured file holds two
matrix profiles, no ``<matrix>`` and no ``<speakers>``.
"""

import json
import re
from typing import Any

import pytest
from apps import app_manager
from fake_mac_http import BEFORE_XML, Left
from fastapi.testclient import TestClient
from mac_matrix_files import listing, row, rows_of, with_matrix, with_profile
from mac_preset_rig import holding
from mac_rig import MacRig, MatrixSide, StartMac, saved

from hqptuner.presets import presetlane

BAUER = '<plugin enabled="1" level="6" type="bauer"/>'
_PROFILE = re.compile(rb"<matrix_profile .*?(?:</matrix_profile>|/>(?=<matrix_profile|</engine>))", re.DOTALL)
#: The captured config with no profile at all.
BARE = re.sub(rb"\s*<matrix_profile .*</matrix_profile>", b"", BEFORE_XML, flags=re.DOTALL)
NIGHT = with_profile("Night", *rows_of("iir:type=peak;f=100", ""), xml=BEFORE_XML, plugins=BAUER)
#: A profile saved without a post-processing chain.
PLAIN = with_profile("Night", *rows_of("iir:type=peak;f=100", ""), xml=BARE)
DAY = with_profile("Day", *rows_of("iir:type=peak;f=900", ""), xml=BARE)
#: A running matrix with a chain of its own.
CROSSFED = with_matrix(*rows_of("", ""), xml=DAY, plugins=BAUER, enabled="1")
EMPTY_PROFILE = BARE.replace(b"</engine>", b'<matrix_profile name="Hollow"/></engine>')


def profiles(xml: bytes) -> list[bytes]:
    """Every saved matrix profile of ``xml``, as its bytes."""
    return _PROFILE.findall(xml)


def with_speakers(switch: str, level: str, distance: str = "120", xml: bytes = BEFORE_XML) -> bytes:
    """``xml`` with a ``<speakers>`` element of two channels, the second one's level and distance as given."""
    element = (
        f'\n\t<speakers enabled="{switch}">\n\t\t<speaker channel="0" distance="100" level="0"/>'
        f'\n\t\t<speaker channel="1" distance="{distance}" level="{level}"/>\n\t</speakers>'
    )
    return xml.replace(b"\n</hqplayerd>", element.encode() + b"\n</hqplayerd>")


def speakers(xml: bytes) -> list[bytes]:
    """The ``<speakers>`` elements of ``xml``, as their bytes."""
    return re.findall(rb"<speakers .*?</speakers>", xml, re.DOTALL)


def stored(mac: MacRig, name: str = "Lounge") -> bytes:
    return mac.manager.presetops.store.read(name)


async def autosaved(start: StartMac, preset: bytes, running: bytes) -> bytes:
    """What the active preset ``preset`` holds once the config ``running`` was auto-saved into it."""
    mac = await holding(start(before=running), active="Lounge", Lounge=preset)
    await presetlane.autosave(mac.manager)
    return stored(mac)


@pytest.mark.parametrize(
    ("preset", "running"),
    [
        (NIGHT, BEFORE_XML),
        (NIGHT, DAY),
        (NIGHT, BARE),
        (NIGHT, with_matrix(*rows_of("", ""), xml=BARE)),
        (PLAIN, CROSSFED),
        (NIGHT, EMPTY_PROFILE),
        (EMPTY_PROFILE, DAY),
        (BARE, DAY),
    ],
    ids=[
        "one the running file lacks",
        "none the running file has",
        "a running file with none",
        "a running file with a matrix and none",
        "one with no post-processing, beside a running one",
        "an empty one running",
        "an empty one stored",
        "none stored",
    ],
)
async def test_mac_auto_save_leaves_the_presets_own_matrix_profiles_byte_for_byte(
    start_mac: StartMac, preset: bytes, running: bytes
) -> None:
    assert profiles(await autosaved(start_mac, preset, running)) == profiles(preset)


@pytest.mark.parametrize(
    ("running", "matrices"), [(BARE, 0), (with_matrix(*rows_of("", ""), xml=BARE), 1)], ids=["none", "one"]
)
async def test_mac_auto_save_keeping_profiles_stores_a_matrix_only_where_one_runs(
    start_mac: StartMac, running: bytes, matrices: int
) -> None:
    assert (await autosaved(start_mac, NIGHT, running)).count(b"<matrix ") == matrices


async def test_mac_auto_save_keeping_profiles_stores_every_other_running_setting(start_mac: StartMac) -> None:
    held = await autosaved(start_mac, NIGHT, saved(BEFORE_XML, fft_size="4096"))
    assert (re.findall(rb'fft_size="(\d+)"', held), len(profiles(held))) == ([b"4096"], 3)


async def test_mac_auto_save_keeps_a_profile_just_saved_into_the_active_preset(start_mac: StartMac) -> None:
    side = MatrixSide(leaves=[Left(page=listing("Default", "Mch-to-Stereo mixdown", "Dusk"))])
    mac = await holding(start_mac(matrix=side), active="Lounge", Lounge=NIGHT)
    save = json.dumps({"name": "Dusk", "rows": [row(0, 1, "-1.5"), row(1, 0)], "presets": ["Lounge"]})
    await mac.manager.applyops.apply({}, {"matrix_profile_save": save})
    await presetlane.autosave(mac.manager)
    assert re.findall(rb'<matrix_profile name="([^"]*)"', stored(mac)) == [
        b"Default",
        b"Mch-to-Stereo mixdown",
        b"Night",
        b"Dusk",
    ]


@pytest.mark.parametrize(("name", "held"), [("Den", DAY), ("Lounge", NIGHT)], ids=["a new name", "a stored one"])
async def test_mac_preset_save_takes_the_running_profiles_only_under_a_new_name(
    start_mac: StartMac, name: str, held: bytes
) -> None:
    mac = await holding(start_mac(before=DAY), Lounge=NIGHT)
    await mac.manager.presetops.save_preset(name)
    assert profiles(stored(mac, name)) == profiles(held)


# --- speaker settings: the preset's own, until the user changes the running ones ---

OWN = with_speakers("1", "-3")
LEFT = with_speakers("0", "-6")
LEFT_REWRITTEN = with_speakers("0", "-6.0", "120.00")


async def loaded(start: StartMac, preset: bytes, left: bytes) -> MacRig:
    """The rig once ``Lounge``, being ``preset``, was loaded and the daemon left the file ``left``."""
    mac = await holding(start(left, before=left), Lounge=preset)
    await presetlane.load(mac.manager, "Lounge")
    return mac


@pytest.mark.parametrize("restarted", [False, True], ids=["", "and HQPTuner restarted"])
@pytest.mark.parametrize(
    ("preset", "left", "running"),
    [
        (OWN, LEFT, LEFT),
        (OWN, LEFT, LEFT_REWRITTEN),
        (OWN, BEFORE_XML, BEFORE_XML),
        (BEFORE_XML, LEFT, LEFT),
    ],
    ids=["other settings running", "the same ones written another way", "none running", "none stored"],
)
async def test_mac_auto_save_after_a_load_keeps_the_presets_own_speakers(
    start_mac: StartMac, preset: bytes, left: bytes, running: bytes, *, restarted: bool
) -> None:
    mac = await loaded(start_mac, preset, left)
    mac.daemon.config_file.write_bytes(running)
    await presetlane.autosave(await mac.restart() if restarted else mac.manager)
    assert speakers(stored(mac)) == speakers(preset)


@pytest.mark.parametrize(
    "changed",
    [with_speakers("1", "-6"), with_speakers("0", "-7"), with_speakers("0", "-6", "130"), BEFORE_XML],
    ids=["the switch", "a level", "a distance", "none any more"],
)
async def test_mac_auto_save_stores_the_speakers_changed_since_the_load(start_mac: StartMac, changed: bytes) -> None:
    mac = await loaded(start_mac, OWN, LEFT)
    mac.daemon.config_file.write_bytes(changed)
    await presetlane.autosave(mac.manager)
    assert speakers(stored(mac)) == speakers(changed)


async def test_mac_auto_save_stores_speakers_changed_and_then_put_back_to_what_the_load_left(
    start_mac: StartMac,
) -> None:
    mac = await loaded(start_mac, OWN, LEFT)
    for running in (with_speakers("0", "-7"), LEFT):
        mac.daemon.config_file.write_bytes(running)
        await presetlane.autosave(mac.manager)
    assert speakers(stored(mac)) == speakers(LEFT)


async def test_mac_preset_save_under_another_name_than_the_loaded_one_takes_the_running_speakers(
    start_mac: StartMac,
) -> None:
    mac = await loaded(start_mac, OWN, LEFT)
    mac.manager.presetops.store.save("Den", OWN)
    await mac.manager.presetops.save_preset("Den")
    assert speakers(stored(mac, "Den")) == speakers(LEFT)


# --- every other platform: the file is the truth ---


@pytest.mark.parametrize(
    ("running", "names"),
    [({}, []), ({"Day": {"rows": [], "plugins": []}}, [b"Day"])],
    ids=["none running", "another running"],
)
def test_a_save_on_another_platform_takes_the_running_profiles_and_speakers(
    http_client: TestClient, http_daemon: dict[str, Any], running: dict[str, object], names: list[bytes]
) -> None:
    store = app_manager(http_client).presetops.store
    store.save("Lounge", with_speakers("1", "-3", xml=NIGHT))
    http_daemon["_profiles"] = running
    http_client.post("/api/profile/save", json={"name": "Lounge"})
    held = store.read("Lounge")
    assert (re.findall(rb'<matrix_profile name="([^"]*)"', held), speakers(held)) == (names, [])
