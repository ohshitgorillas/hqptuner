"""An uploaded filter reaches a Mac daemon in the file field of the row that uses it, and the row takes its new name.

The daemon stores an upload under a name of its own and writes that path into the row. Whether it adds it to the row's
other stages or puts it in their place is not known, so both are written out here.
"""

import pytest
from conftest import minimal_wave
from fake_mac_http import BEFORE_XML, Left
from mac_matrix_files import Row, rows_of, staged, with_matrix
from mac_rig import MacRig, MatrixSide, StartMac

from hqptuner.lanes.http.restore import RestoreConverged, RestoreOutcome, RestoreUnconverged

HOME = "/var/lib/hqplayer/home"
LOWPASS = "iir:type=lp;f=90;q=0.7"
#: The names the daemon gives the uploads of the second row, and of the first.
SECOND = f"{HOME}/impulse_1-0.wav"
SECOND_AGAIN = f"{HOME}/impulse_1-1.wav"
FIRST = f"{HOME}/impulse_0-0.wav"
#: Two uploads that differ by their size.
ROOM, HALL = minimal_wave(48), minimal_wave(64)


def file_of(*processes: str) -> bytes:
    return with_matrix(*rows_of(*processes))


def parked(mac: MacRig, name: str = "room.wav", data: bytes = ROOM) -> str:
    """Upload a filter, and return the path the browser puts in a row for it."""
    return mac.manager.presetops.park_filter(name, data)["path"]


def still_parked(mac: MacRig) -> list[str]:
    return list(mac.manager.presetops.parked_filter_members())


def chains(mac: MacRig, row: int = 1) -> list[str]:
    """What each ``/matrix`` post put in a row's process field."""
    return [post.fields[f"process_{row}"] for post in mac.daemon.sent("/matrix")]


def uploads(mac: MacRig, row: int = 1) -> list[list[tuple[str, bytes]]]:
    """The files each ``/matrix`` post carried in a row's file field; none for the empty part of an unused input."""
    return [[part for part in post.files[f"filter_{row}"] if part != ("", b"")] for post in mac.daemon.sent("/matrix")]


async def apply(mac: MacRig, rows: list[Row]) -> RestoreOutcome | None:
    report = await mac.manager.applyops.apply({}, staged(*rows))
    return None if report.persistent is None else report.persistent.outcome


async def test_mac_filter_upload_goes_in_the_file_field_of_its_row(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(file_of("", SECOND))]))
    await apply(mac, rows_of("", parked(mac)))
    assert mac.daemon.posts[0].files == {
        "import": [("", b"")],
        "filter_0": [("", b"")],
        "filter_1": [("room.wav", ROOM)],
    }


async def test_mac_filter_upload_never_sends_its_parked_path(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(file_of("", f"{LOWPASS},{SECOND}"))]))
    path = parked(mac)
    await apply(mac, rows_of("", f"{LOWPASS},{path}"))
    assert chains(mac) == [LOWPASS]


@pytest.mark.parametrize(
    ("left", "posted"),
    [
        ([file_of("", f"{LOWPASS},{SECOND}")], [LOWPASS]),
        ([file_of("", SECOND), file_of("", f"{LOWPASS},{SECOND}")], [LOWPASS, f"{LOWPASS},{SECOND}"]),
    ],
    ids=["added after the other stage", "put in its place"],
)
async def test_mac_filter_upload_ends_up_where_the_user_put_it(
    start_mac: StartMac, left: list[bytes], posted: list[str]
) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(xml) for xml in left]))
    outcome = await apply(mac, rows_of("", f"{LOWPASS},{parked(mac)}"))
    assert (outcome, chains(mac)) == (RestoreOutcome.APPLIED, posted)


async def test_mac_filter_upload_is_sent_once_when_the_row_has_to_be_posted_again(start_mac: StartMac) -> None:
    left = [Left(file_of("", SECOND)), Left(file_of("", f"{LOWPASS},{SECOND}"))]
    mac = await start_mac(matrix=MatrixSide(leaves=left))
    await apply(mac, rows_of("", f"{LOWPASS},{parked(mac)}"))
    assert uploads(mac) == [[("room.wav", ROOM)], []]


async def test_mac_filter_upload_before_another_stage_is_put_back_in_front_of_it(start_mac: StartMac) -> None:
    left = [Left(file_of("", f"{LOWPASS},{SECOND}")), Left(file_of("", f"{SECOND},{LOWPASS}"))]
    mac = await start_mac(matrix=MatrixSide(leaves=left))
    outcome = await apply(mac, rows_of("", f"{parked(mac)},{LOWPASS}"))
    assert (outcome, chains(mac)[-1]) == (RestoreOutcome.APPLIED, f"{SECOND},{LOWPASS}")


async def test_mac_filter_upload_keeps_the_order_of_two_files_in_one_row(start_mac: StartMac) -> None:
    left = [Left(file_of("", f"{SECOND},{SECOND_AGAIN}")), Left(file_of("", f"{SECOND},{LOWPASS},{SECOND_AGAIN}"))]
    mac = await start_mac(matrix=MatrixSide(leaves=left))
    room, hall = parked(mac), parked(mac, "hall.wav", HALL)
    outcome = await apply(mac, rows_of("", f"{hall},{LOWPASS},{room}"))
    assert (outcome, uploads(mac)[0], chains(mac)[-1]) == (
        RestoreOutcome.APPLIED,
        [("hall.wav", HALL), ("room.wav", ROOM)],
        f"{SECOND},{LOWPASS},{SECOND_AGAIN}",
    )


async def test_mac_filter_upload_used_in_two_rows_goes_in_both(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(file_of(FIRST, SECOND))]))
    path = parked(mac)
    outcome = await apply(mac, rows_of(path, path))
    assert (outcome, uploads(mac, 0), uploads(mac, 1)) == (
        RestoreOutcome.APPLIED,
        [[("room.wav", ROOM)]],
        [[("room.wav", ROOM)]],
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (file_of("", ""), file_of("", "")),
        (file_of(SECOND, ""), file_of(SECOND, SECOND)),
        (file_of("", ""), file_of("", f"{SECOND},{SECOND_AGAIN}")),
    ],
    ids=["no new stage", "a name another row uses", "more names than files"],
)
async def test_mac_filter_upload_the_daemon_did_not_take_is_reported_and_stays_parked(
    start_mac: StartMac, before: bytes, after: bytes
) -> None:
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(after)]))
    rows = rows_of(SECOND if SECOND.encode() in before else "", parked(mac))
    report = await mac.manager.applyops.apply({}, staged(*rows))
    assert isinstance(report.persistent, RestoreUnconverged)
    assert (list(report.persistent.diff), still_parked(mac)) == (["matrix_pipelines"], ["data/room.wav"])


async def test_mac_filter_upload_under_a_wrong_name_is_not_sent_again(start_mac: StartMac) -> None:
    mac = await start_mac(before=file_of(SECOND, ""), matrix=MatrixSide(leaves=[Left(file_of(SECOND, SECOND))]))
    await apply(mac, rows_of(SECOND, parked(mac)))
    assert uploads(mac) == [[("room.wav", ROOM)]]


async def test_mac_filter_upload_ignored_at_first_is_sent_again(start_mac: StartMac) -> None:
    left = [Left(file_of("", "")), Left(file_of("", SECOND))]
    mac = await start_mac(matrix=MatrixSide(leaves=left))
    outcome = await apply(mac, rows_of("", parked(mac)))
    assert (outcome, uploads(mac)) == (RestoreOutcome.APPLIED, [[("room.wav", ROOM)]] * 2)


async def test_mac_filter_upload_in_place_of_an_earlier_one_goes_only_once_that_is_gone(start_mac: StartMac) -> None:
    left = [Left(file_of("", "")), Left(file_of("", SECOND))]
    mac = await start_mac(before=file_of("", SECOND), matrix=MatrixSide(leaves=left))
    outcome = await apply(mac, rows_of("", parked(mac)))
    assert (outcome, chains(mac), uploads(mac)) == (
        RestoreOutcome.APPLIED,
        ["", ""],
        [[], [("room.wav", ROOM)]],
    )


async def test_mac_filter_upload_has_passes_left_to_place_it_after_making_room(start_mac: StartMac) -> None:
    left = [
        Left(file_of("", SECOND)),
        Left(file_of("", LOWPASS)),
        Left(file_of("", LOWPASS)),
        Left(file_of("", SECOND)),
        Left(file_of("", f"{LOWPASS},{SECOND}")),
    ]
    mac = await start_mac(before=file_of("", SECOND), matrix=MatrixSide(leaves=left))
    assert await apply(mac, rows_of("", f"{LOWPASS},{parked(mac)}")) is RestoreOutcome.APPLIED


async def test_mac_filter_upload_is_never_sent_while_the_earlier_one_stays(start_mac: StartMac) -> None:
    mac = await start_mac(before=file_of("", SECOND), matrix=MatrixSide(leaves=[Left()]))
    outcome = await apply(mac, rows_of("", parked(mac)))
    assert (outcome, {len(files) for files in uploads(mac)}, still_parked(mac)) == (
        RestoreOutcome.UNCONVERGED,
        {0},
        ["data/room.wav"],
    )


async def test_mac_filter_upload_applied_leaves_the_park_and_one_no_row_names_stays(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(file_of("", SECOND))]))
    parked(mac, "hall.wav", HALL)
    await apply(mac, rows_of("", parked(mac)))
    assert still_parked(mac) == ["data/hall.wav"]


async def test_mac_filter_upload_in_a_row_past_the_page_is_reported_and_not_sent(start_mac: StartMac) -> None:
    mac = await start_mac(before=BEFORE_XML, matrix=MatrixSide())
    outcome = await apply(mac, rows_of("", "", parked(mac)))
    assert (outcome, mac.daemon.paths(), still_parked(mac)) == (RestoreOutcome.UNCONVERGED, [], ["data/room.wav"])


async def test_mac_filter_upload_goes_beside_a_filter_the_daemon_already_has(start_mac: StartMac) -> None:
    left = file_of(f"{HOME}/kept.wav", SECOND)
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(left)]))
    report = await mac.manager.applyops.apply({}, staged(*rows_of(f"{HOME}/kept.wav", parked(mac))))
    assert (isinstance(report.persistent, RestoreConverged), chains(mac, 0)) == (True, [f"{HOME}/kept.wav"])
