"""Picking a preset on a Mac daemon shows the CoreAudio settings it holds, before any apply.

A preset holds its device by id and name, and the id may stand for another device by now, so the preview finds it by
name in the page's list. The captured page lists 110, 69, 83, 90 and 95, and not the 114 of the captured config.
"""

from pathlib import Path

import pytest
from fake_mac_http import BEFORE_XML
from mac_devices import IPHONE, OWN, TEAMS, Device, with_device
from mac_preset_rig import MacApi, mac_api
from mac_rig import saved


def previewed(api: MacApi) -> dict[str, str]:
    """The settings the preview of ``Lounge`` shows."""
    fields: dict[str, str] = api.lanes.client.get("/api/preset/Lounge").json()["config"]
    return fields


def test_mac_preset_preview_shows_the_presets_coreaudio_settings_and_not_the_running_ones(tmp_path: Path) -> None:
    preset = saved(BEFORE_XML, channel_offset="2", dac_bits="24", pack_sdm="1", any_dsd="1")
    names = ("coreaudio_offset", "coreaudio_bits", "coreaudio_dop", "coreaudio_anydsd")
    with mac_api(tmp_path, Lounge=preset) as api:
        fields = previewed(api)
    assert [fields.get(name) for name in names] == ["2", "24", "1", "1"]


@pytest.mark.parametrize(
    ("device", "shown"),
    [((IPHONE[0], TEAMS[1]), TEAMS[0]), (OWN, "")],
    ids=["its id given to another device", "not listed"],
)
def test_mac_preset_preview_shows_the_presets_device_as_the_page_lists_its_name(
    tmp_path: Path, device: Device, shown: str
) -> None:
    with mac_api(tmp_path, Lounge=with_device(device, BEFORE_XML)) as api:
        fields = previewed(api)
    assert fields.get("coreaudio_device") == shown
