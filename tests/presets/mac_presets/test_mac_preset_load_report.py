"""What the page is told of a preset loaded on a Mac daemon: over the apply that switches to it, and over its own route.

The captured page lists no 114, the device of the captured config, so a daemon that keeps running replaces it.
"""

from pathlib import Path

import pytest
from conftest import minimal_wave
from fake_mac_http import BEFORE_XML
from mac_preset_rig import MacApi, applied, mac_api
from mac_rig import saved

LOUNGE = saved(BEFORE_XML, fft_size="4096")
#: The preset landed on another device than its own.
SWAPPED = saved(LOUNGE, device="110", dev_name="iPhone Microphone")
SHANLING = {"field": "coreaudio_device", "wanted": "Shanling M8", "in_use": "iPhone Microphone"}


def switch(api: MacApi, **body: object) -> dict[str, object]:
    """The report of an apply that switches to ``Lounge``."""
    report: dict[str, object] = api.post("/api/config/apply", switch_to="Lounge", **body)["report"]
    return report


def persistent(report: dict[str, object], *keys: str) -> tuple[object, ...]:
    """These keys of a report's persistent half, None for one it lacks."""
    half = report.get("persistent")
    return tuple(half.get(key) if isinstance(half, dict) else half for key in keys)


def test_mac_preset_load_report_names_the_setting_a_switch_left_behind(tmp_path: Path) -> None:
    with mac_api(tmp_path, BEFORE_XML, Lounge=LOUNGE) as api:
        report = switch(api)
    diff = {"fft_size": {"want": "4096", "got": "512"}}
    assert persistent(report, "applied", "reason", "diff") == (None, "unconverged", diff)


def test_mac_preset_load_report_leaves_the_edits_staged_that_were_to_follow_a_failed_switch(tmp_path: Path) -> None:
    with mac_api(tmp_path, BEFORE_XML, Lounge=LOUNGE) as api:
        api.stage(quick_pause="1")
        switch(api)
        assert api.staged() == {"quick_pause": "1"}


def test_mac_preset_load_report_of_a_failed_switch_sends_no_live_edit(tmp_path: Path) -> None:
    with mac_api(tmp_path, BEFORE_XML, Lounge=LOUNGE) as api:
        api.lanes.post("/api/config/stage", {"live": {"volume": {"value": "-20"}}})
        report = switch(api)
        assert (report["live"], "Volume" in [name for name, _ in api.lanes.control_log]) == ([], False)


def test_mac_preset_load_report_of_a_failed_switch_saves_no_preset(tmp_path: Path) -> None:
    with mac_api(tmp_path, BEFORE_XML, Lounge=LOUNGE) as api:
        switch(api, save={"name": "Den"})
        assert api.store.names() == ["Lounge"]


def test_mac_preset_load_report_names_the_device_a_switch_was_given_another_for(tmp_path: Path) -> None:
    with mac_api(tmp_path, SWAPPED, Lounge=LOUNGE) as api:
        assert persistent(switch(api), "applied", "replaced") == (True, [SHANLING])


@pytest.mark.parametrize(
    ("staged", "written", "named"),
    [
        ({"quick_pause": "1"}, applied(SWAPPED, quick_pause="1"), [SHANLING]),
        ({"coreaudio_device": "83"}, applied(SWAPPED, device="83", dev_name="MacBook Pro Speakers"), []),
    ],
    ids=["an unrelated edit", "another device picked"],
)
def test_mac_preset_load_report_carries_the_loads_device_beside_the_edits_that_followed_it(
    tmp_path: Path, staged: dict[str, str], written: bytes, named: list[dict[str, str]]
) -> None:
    with mac_api(tmp_path, SWAPPED, written, Lounge=LOUNGE) as api:
        api.stage(**staged)
        report = switch(api)
        assert (*persistent(report, "applied", "replaced"), api.staged()) == (True, named, {})


def test_mac_preset_load_report_of_a_landed_switch_releases_no_parked_upload(tmp_path: Path) -> None:
    with mac_api(tmp_path, LOUNGE, Lounge=LOUNGE) as api:
        api.manager.presetops.park_filter("room.wav", minimal_wave())
        before = api.manager.presetops.parked_filter_members()
        switch(api)
        assert (api.store.active, api.manager.presetops.parked_filter_members()) == ("Lounge", before)


@pytest.mark.parametrize(
    ("written", "name", "key", "value"),
    [
        (LOUNGE, "Lounge", "replaced", []),
        (SWAPPED, "Lounge", "replaced", [SHANLING]),
        (BEFORE_XML, "", "diff", {"fft_size": {"want": "4096", "got": "512"}}),
    ],
    ids=["landed", "landed on another device", "not landed"],
)
def test_mac_preset_load_route_answers_the_active_preset_and_what_the_load_left(
    tmp_path: Path, written: bytes, name: str, key: str, value: object
) -> None:
    with mac_api(tmp_path, written, active="Attic", Attic=BEFORE_XML, Lounge=LOUNGE) as api:
        answer = api.post("/api/profile/load", name="Lounge")
    assert (answer["name"], *persistent(answer, key)) == (name, value)
