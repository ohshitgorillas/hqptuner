"""A profile saved beside an uploaded filter names the file as the Mac daemon stored it, never by its parked path.

The save's rows reach two places, the daemon's ``/matrix/save`` and the stored presets the save is aimed at.
"""

import json
import re

import pytest
from audit_records import last
from fake_mac_http import BEFORE_XML, Left
from mac_matrix_files import FIRST, HOME, LOWPASS, NIGHT_SAVED, SECOND, STOCK, Row, rows_of, save, staged, with_matrix
from mac_rig import MacRig, MatrixSide, StartMac, parked

from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged


def aimed_at_office(*rows: Row, name: str = "Night") -> dict[str, str]:
    """The staged save of ``rows``, aimed at the stored preset "Office" as well."""
    return save(name, *rows, presets=["Office"])


def saved_chains(mac: MacRig) -> list[list[str]]:
    """The process fields of both rows, as each ``/matrix/save`` post had them."""
    return [[post.fields[f"process_{row}"] for row in (0, 1)] for post in mac.daemon.sent("/matrix/save")]


def stored_chains(manager: ConnectionManager) -> list[str]:
    """The process chains of the profile "Night" in the stored preset, read by the element's documented shape."""
    xml = manager.presetops.store.read("Office").decode()
    found = re.search(r'<matrix_profile\b[^>]*name="Night"[^>]*>(.*?)</matrix_profile>', xml, re.DOTALL)
    return re.findall(r'process="([^"]*)"', found.group(1)) if found else []


async def test_mac_filter_names_reach_the_profile_the_daemon_saves(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", SECOND))), NIGHT_SAVED]))
    rows = rows_of("", parked(mac.manager))
    await mac.manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert saved_chains(mac) == [["", SECOND]]


async def test_mac_filter_names_reach_the_stored_preset_the_save_is_aimed_at(start_mac: StartMac) -> None:
    mac = await start_mac(
        matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", f"{LOWPASS},{SECOND}"))), NIGHT_SAVED])
    )
    mac.manager.presetops.store.save("Office", with_matrix(*rows_of("", "")))
    rows = rows_of("", f"{LOWPASS},{parked(mac.manager)}")
    await mac.manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert stored_chains(mac.manager) == ["", f"{LOWPASS},{SECOND}"]


async def test_mac_filter_names_are_the_ones_the_audit_log_records(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", SECOND))), NIGHT_SAVED]))
    rows = rows_of("", parked(mac.manager))
    await mac.manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert SECOND in json.dumps(last(mac.audit_log, "profile.write"))


async def test_mac_filter_names_differ_by_row_for_one_file_used_in_two(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of(FIRST, SECOND))), NIGHT_SAVED]))
    path = parked(mac.manager)
    await mac.manager.applyops.apply({}, {**staged(*rows_of(path, path)), **aimed_at_office(*rows_of(path, path))})
    assert saved_chains(mac) == [[FIRST, SECOND]]


async def test_mac_filter_names_come_from_another_row_where_the_saved_one_got_none(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", SECOND))), NIGHT_SAVED]))
    path = parked(mac.manager)
    await mac.manager.applyops.apply({}, {**staged(*rows_of("", path)), **aimed_at_office(*rows_of(path, ""))})
    assert saved_chains(mac) == [[SECOND, ""]]


async def test_mac_filter_names_may_be_the_very_path_the_upload_was_parked_for(start_mac: StartMac) -> None:
    kept = f"{HOME}/room.wav"
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", kept))), NIGHT_SAVED]))
    rows = rows_of("", parked(mac.manager))
    await mac.manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert saved_chains(mac) == [["", kept]]


@pytest.mark.parametrize("name", ["Night", STOCK], ids=["under a new name", "over a stored profile"])
async def test_mac_filter_names_nobody_gave_keep_the_save_from_being_sent(start_mac: StartMac, name: str) -> None:
    mac = await start_mac(matrix=MatrixSide())
    report = await mac.manager.applyops.apply({}, aimed_at_office(*rows_of("", parked(mac.manager)), name=name))
    assert isinstance(report.persistent, RestoreUnconverged)
    assert (list(report.persistent.diff), mac.daemon.paths()) == (["matrix_profiles"], [])


async def test_mac_filter_names_missing_after_a_refused_upload_keep_the_save_from_being_sent(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(before=BEFORE_XML, matrix=MatrixSide(leaves=[Left(with_matrix(*rows_of("", "")))]))
    rows = rows_of("", parked(mac.manager))
    report = await mac.manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert isinstance(report.persistent, RestoreUnconverged)
    assert (set(report.persistent.diff), set(mac.daemon.paths())) == (
        {"matrix_pipelines", "matrix_profiles"},
        {"/matrix"},
    )


async def test_other_platforms_save_the_path_the_upload_was_staged_with(http_manager: ConnectionManager) -> None:
    http_manager.presetops.store.save("Office", with_matrix(*rows_of("", "")))
    path = parked(http_manager)
    rows = rows_of("", path)
    report = await http_manager.applyops.apply({}, {**staged(*rows), **aimed_at_office(*rows)})
    assert (report.persistent and report.persistent.outcome, stored_chains(http_manager)) == (
        RestoreOutcome.APPLIED,
        ["", path],
    )
