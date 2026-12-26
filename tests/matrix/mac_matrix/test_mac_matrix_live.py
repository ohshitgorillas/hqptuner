"""A matrix apply on a Mac keeps the profile that is playing: a form post brings the daemon back on its own matrix, so
that matrix has to become the profile's."""

import json

import pytest
from fake_mac_http import BEFORE_XML, MATRIX_PAGE, Left
from mac_matrix_files import Row, matrix_page, row, rows_of, staged, ticked, with_matrix, with_profile
from mac_rig import MacRig, MatrixSide, StartMac, saved

from hqptuner.lanes.http import restore

STOCK = "Mch-to-Stereo mixdown"
#: What the page shows while a profile plays, at gains no file here holds.
SHOWN = [row(0, 1, "-1.5"), row(1, 0, "-1.6")]
CROSSFEED = {"post_bauer_enabled": "1"}
LOUD = '<plugin enabled="1" type="loudness"/>'


def playing(name: str, page: str, after_config: str | None = None) -> MatrixSide:
    """A daemon playing ``name``, showing ``page``; its posts leave the file as it is."""
    return MatrixSide(page=page, page_after_config=after_config, control={"matrix_profile": name}, leaves=[Left()])


def posted_rows(mac: MacRig) -> list[Row]:
    """The pipeline table of the first ``/matrix`` post."""
    sent = mac.daemon.sent("/matrix")[0].fields
    columns = ("source", "gain", "gainunit", "mixdown", "process")
    count = sum(name.startswith("process_") for name in sent)
    return [{column: sent[f"{column}_{i}"] for column in columns} for i in range(count)]


@pytest.mark.parametrize(
    "before",
    [BEFORE_XML, with_profile("Night", *rows_of("", ""), xml=BEFORE_XML), with_matrix(*rows_of("", ""))],
    ids=["other rows in the file's copy", "another profile in the file", "a matrix of its own in the file"],
)
async def test_mac_matrix_live_profile_is_posted_as_the_page_shows_it(start_mac: StartMac, before: bytes) -> None:
    mac = await start_mac(before=before, matrix=playing(STOCK, matrix_page(*SHOWN, active=STOCK)))
    await restore.apply(mac.manager, CROSSFEED)
    assert posted_rows(mac) == SHOWN


async def test_mac_matrix_live_post_processing_is_the_pages_and_not_the_file_copys(start_mac: StartMac) -> None:
    before = with_profile("Night", *rows_of("", ""), plugins=LOUD)
    page = ticked("post_correction_enabled", matrix_page(*SHOWN, active="Night"))
    mac = await start_mac(before=before, matrix=playing("Night", page))
    await restore.apply(mac.manager, CROSSFEED)
    sent = mac.daemon.posts[0].fields
    boxes = {name for name in sent if name.endswith("_enabled")}
    assert boxes == {"post_correction_enabled", "post_bauer_enabled"}


async def test_mac_matrix_live_profile_in_no_file_is_posted_as_the_page_shows_it(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=playing("Unsaved", matrix_page(*SHOWN, active="Unsaved")))
    await restore.apply(mac.manager, CROSSFEED)
    assert posted_rows(mac) == SHOWN


async def test_mac_matrix_live_filter_shown_by_its_name_is_posted_by_the_path_in_the_file(start_mac: StartMac) -> None:
    shown = rows_of("iir:type=lp;f=90,room.wav", "other.wav")
    before = with_profile("Night", *rows_of("/x/home/room.wav", "/x/home/room.wav"))
    mac = await start_mac(before=before, matrix=playing("Night", matrix_page(*shown, active="Night")))
    await restore.apply(mac.manager, CROSSFEED)
    chains = [r["process"] for r in posted_rows(mac)]
    assert chains == ["iir:type=lp;f=90,/x/home/room.wav", "other.wav"]


async def test_mac_matrix_live_dac_with_no_option_marked_is_the_file_copys(start_mac: StartMac) -> None:
    before = with_profile("Night", *rows_of("", ""), plugins='<plugin dac0="Holo" enabled="1" type="correction"/>')
    page = matrix_page(*SHOWN, active="Night").replace('<option value="" selected>[none]', '<option value="">[none]')
    mac = await start_mac(before=before, matrix=playing("Night", page))
    await restore.apply(mac.manager, CROSSFEED)
    assert mac.daemon.posts[0].fields["post_correction_dac0"] == "Holo"


async def test_mac_matrix_live_profile_the_page_does_not_name_is_posted_from_the_file(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=playing(STOCK, matrix_page(*SHOWN, active="Default")))
    await restore.apply(mac.manager, CROSSFEED)
    assert posted_rows(mac) == [row(0, 0, "-7.8"), row(1, 1, "-7.8")]


async def test_mac_matrix_live_profile_neither_names_leaves_the_files_own_matrix(start_mac: StartMac) -> None:
    before = with_matrix(row(1, 1, "-9"), row(0, 0, "-9"))
    mac = await start_mac(before=before, matrix=playing("Ghost", matrix_page(*SHOWN, active="Default")))
    await restore.apply(mac.manager, CROSSFEED)
    assert posted_rows(mac) == [row(1, 1, "-9"), row(0, 0, "-9")]


async def test_mac_matrix_live_profile_is_read_before_the_config_post_ends_it(start_mac: StartMac) -> None:
    paused = saved(BEFORE_XML, auto_family="1", quick_pause="1")
    page = matrix_page(*SHOWN, active=STOCK)
    mac = await start_mac(paused, matrix=playing(STOCK, page, after_config=MATRIX_PAGE))
    await restore.apply(mac.manager, {"quick_pause": "1", **CROSSFEED})
    assert posted_rows(mac) == SHOWN


@pytest.mark.parametrize(
    ("name", "further"),
    [
        (STOCK, [("2", "0", "-12.6"), ("2", "1", "-12.6"), ("4", "0", "-13.8")]),
        ("Unsaved", [("2", "2", "0"), ("3", "3", "0"), ("4", "4", "0")]),
    ],
    ids=["in the file", "in no file"],
)
async def test_mac_matrix_live_rows_the_first_page_had_no_room_for_come_from_the_files_copy(
    start_mac: StartMac, name: str, further: list[tuple[str, str, str]]
) -> None:
    wider = saved(BEFORE_XML, auto_family="1", pipelines="5")
    after = matrix_page(*[row(0, 0, "-9")] * 5)
    mac = await start_mac(wider, matrix=playing(name, matrix_page(*SHOWN, active=name), after_config=after))
    await restore.apply(mac.manager, {"pipelines": "5", **CROSSFEED})
    rows = posted_rows(mac)
    assert [(r["source"], r["mixdown"], r["gain"]) for r in rows[2:]] == further


@pytest.mark.parametrize(
    ("before", "rows"),
    [
        (with_matrix(row(1, 1, "-9"), row(0, 0, "-9")), [row(1, 1, "-9"), row(0, 0, "-9")]),
        (BEFORE_XML, rows_of("", "")),
    ],
    ids=["a matrix in the file", "none in the file"],
)
async def test_mac_matrix_live_profile_deleted_by_the_same_apply_is_not_kept(
    start_mac: StartMac, before: bytes, rows: list[Row]
) -> None:
    page = ticked("post_loudness_enabled", matrix_page(*SHOWN, active=STOCK))
    mac = await start_mac(before=before, matrix=playing(STOCK, page))
    delete = {"matrix_profile_delete": json.dumps({"name": STOCK, "presets": []})}
    await restore.apply(mac.manager, {**CROSSFEED, **delete})
    loud = mac.daemon.posts[0].fields.get("post_loudness_enabled")
    assert (posted_rows(mac), loud) == (rows, None)


async def test_mac_matrix_live_profile_is_posted_the_same_again_on_a_retry(start_mac: StartMac) -> None:
    side = MatrixSide(
        page=matrix_page(*SHOWN, active=STOCK),
        control={"matrix_profile": STOCK},
        leaves=[Left(with_matrix(*rows_of("", "")), MATRIX_PAGE)],
    )
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, CROSSFEED)
    assert [post.fields["gain_0"] for post in mac.daemon.posts] == ["-1.5", "-1.5", "-1.5"]


async def test_mac_matrix_live_staged_table_goes_over_the_profiles(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=playing(STOCK, matrix_page(*SHOWN, active=STOCK)))
    await restore.apply(mac.manager, staged(row(0, 0, "-4"), row(1, 1, "-4")))
    assert posted_rows(mac) == [row(0, 0, "-4"), row(1, 1, "-4")]
