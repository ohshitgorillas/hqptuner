"""A preset loaded on a Mac daemon is put into HQPlayer's own profile list, once the daemon runs it.

What the daemon saves there is what it is running, so a load that did not land must not be saved under the name.
"""

import pytest
from fake_mac_http import BEFORE_XML
from mac_pages import listing
from mac_preset_rig import holding, posted
from mac_rig import MacRig, StartMac, saved

from hqptuner.presets import presetlane

LOUNGE = saved(BEFORE_XML, fft_size="4096")
SAVE = ("/config/profile/save", "Lounge")
DELETE = ("/config/profile/delete", "Lounge")
CONFIG = ("/config", "")


def in_order(mac: MacRig) -> list[tuple[str, str]]:
    """The posts the daemon was sent, each with the profile it names."""
    return [(path, fields.get("profile_name", fields.get("profile", ""))) for path, fields in posted(mac)]


@pytest.mark.parametrize(
    ("page", "after", "written", "posts"),
    [
        (listing("Attic"), [listing("Attic", "Lounge")], LOUNGE, [CONFIG, SAVE]),
        (listing("Lounge"), [listing(), listing("Lounge")], LOUNGE, [CONFIG, DELETE, SAVE]),
        (listing("Lounge"), [listing(), listing("Lounge")], BEFORE_XML, [CONFIG]),
    ],
    ids=["not listed", "listed", "not landed"],
)
async def test_mac_preset_load_puts_the_preset_into_hqplayers_list_after_the_config_it_landed(
    start_mac: StartMac, page: str, after: list[str], written: bytes, posts: list[tuple[str, str]]
) -> None:
    mac = await holding(start_mac(written, page=page, profile_pages=after), Lounge=LOUNGE)
    await presetlane.load(mac.manager, "Lounge")
    assert list(dict.fromkeys(in_order(mac))) == posts


async def test_mac_preset_load_whose_entry_never_shows_leaves_the_preset_active(start_mac: StartMac) -> None:
    mac = await holding(start_mac(LOUNGE, page=listing(), profile_pages=[listing()]), Lounge=LOUNGE)
    answer = await presetlane.load(mac.manager, "Lounge")
    assert (answer.name, mac.manager.presetops.store.active, in_order(mac)[1:]) == ("Lounge", "Lounge", [SAVE])
