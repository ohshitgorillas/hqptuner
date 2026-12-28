"""A preset loaded on a Mac daemon is put into HQPlayer's own profile list, once the daemon runs it.

What the daemon saves there is what it is running, so a load that did not land must not be saved under the name.
"""

import pytest
from fake_mac_http import BEFORE_XML
from mac_pages import RELISTED, listing
from mac_preset_rig import DELETE, SAVE, holding, named
from mac_rig import WIDE_FFT, StartMac

from hqptuner.presets import presetlane

CONFIG = ("/config", "")


@pytest.mark.parametrize(
    ("page", "after", "written", "posts"),
    [
        (listing("Attic"), [listing("Attic", "Lounge")], WIDE_FFT, [CONFIG, SAVE]),
        (listing("Lounge"), RELISTED, WIDE_FFT, [CONFIG, DELETE, SAVE]),
        (listing("Lounge"), RELISTED, BEFORE_XML, [CONFIG]),
    ],
    ids=["not listed", "listed", "not landed"],
)
async def test_mac_preset_load_puts_the_preset_into_hqplayers_list_after_the_config_it_landed(
    start_mac: StartMac, page: str, after: list[str], written: bytes, posts: list[tuple[str, str]]
) -> None:
    mac = await holding(start_mac(written, page=page, profile_pages=after), Lounge=WIDE_FFT)
    await presetlane.load(mac.manager, "Lounge")
    assert list(dict.fromkeys(named(mac.daemon))) == posts


async def test_mac_preset_load_whose_entry_never_shows_leaves_the_preset_active(start_mac: StartMac) -> None:
    mac = await holding(start_mac(WIDE_FFT, page=listing(), profile_pages=[listing()]), Lounge=WIDE_FFT)
    answer = await presetlane.load(mac.manager, "Lounge")
    assert (answer.name, mac.manager.presetops.store.active, named(mac.daemon)[1:]) == ("Lounge", "Lounge", [SAVE])
