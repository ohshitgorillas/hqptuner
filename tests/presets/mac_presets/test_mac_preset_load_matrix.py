"""A preset loaded on a Mac daemon brings its own matrix, through the ``/matrix`` form and after ``/config``.

The form is filled from the preset alone: what the preset leaves out is off or unset, whatever ran before.
"""

import pytest
from conftest import minimal_wave
from fake_mac_http import BEFORE_XML, MATRIX_PAGE, Left
from mac_matrix_files import matrix_page, row, rows_of, ticked, with_matrix, with_profile
from mac_preset_rig import holding
from mac_rig import MacRig, MatrixSide, StartMac, saved

from hqptuner.presets import presetlane

BAUER = '<plugin enabled="1" level="6" type="bauer"/>'
EQ = rows_of("iir:type=peak;f=100", "iir:type=peak;f=200")
OTHER = rows_of("iir:type=peak;f=900", "")
#: A preset with a table, a crossfeed and a pre-ringing limit, all of them on.
LOUNGE = with_matrix(*EQ, plugins=BAUER, enabled="1", iir2fir="2", ringlimit="40")
#: The same table in a preset that says nothing of the rest.
SPARE = LOUNGE.replace(b' expand_hf="0" iir2fir="2" ringlimit="40"', b"").replace(BAUER.encode(), b"")
#: A running matrix with everything on.
LOUD = with_matrix(*OTHER, plugins=BAUER, enabled="1", expand_hf="1", iir2fir="1", ringlimit="70")
LOUD_PAGE = ticked("post_bauer_enabled", ticked("expand_hf", ticked("enabled", matrix_page(*OTHER))))
OFF = with_matrix(*rows_of("", ""))


async def loaded(mac: MacRig) -> MacRig:
    """The rig once the preset ``Lounge`` was loaded."""
    await presetlane.load(mac.manager, "Lounge")
    return mac


def forms(mac: MacRig) -> list[tuple[str, bool]]:
    """The forms the daemon was sent, and whether each came as multipart; the profile list apart."""
    return [(post.path, post.multipart) for post in mac.daemon.posts if not post.path.startswith("/config/profile/")]


def matrix_fields(mac: MacRig) -> dict[str, str]:
    return mac.daemon.sent("/matrix")[0].fields


@pytest.mark.parametrize(
    ("preset", "before", "expected"),
    [
        (LOUNGE, BEFORE_XML, [("/config", False), ("/matrix", True)]),
        (LOUNGE, LOUNGE, [("/config", False)]),
        (BEFORE_XML, BEFORE_XML, [("/config", False)]),
        (BEFORE_XML, OFF, [("/config", False)]),
        (SPARE, LOUNGE.replace(BAUER.encode(), b""), [("/config", False), ("/matrix", True)]),
    ],
    ids=["another matrix", "the same matrix", "no matrix on either side", "none, and one that is off", "a filter mode"],
)
async def test_mac_preset_load_posts_the_matrix_form_after_config_only_for_another_matrix(
    start_mac: StartMac, preset: bytes, before: bytes, expected: list[tuple[str, bool]]
) -> None:
    mac = await holding(start_mac(before, before=before, matrix=MatrixSide(leaves=[Left(preset)])), Lounge=preset)
    assert forms(await loaded(mac)) == expected


@pytest.mark.parametrize(
    ("preset", "expected"),
    [
        (
            LOUNGE,
            {
                "enabled": "1",
                "expand_hf": None,
                "iir2fir": "2",
                "ringlimit": "40",
                "process_0": EQ[0]["process"],
                "process_1": EQ[1]["process"],
                "post_bauer_enabled": "1",
                "post_bauer_level": "6",
            },
        ),
        (
            SPARE,
            {
                "enabled": "1",
                "expand_hf": None,
                "iir2fir": "0",
                "ringlimit": "-1",
                "process_0": EQ[0]["process"],
                "process_1": EQ[1]["process"],
                "post_bauer_enabled": None,
            },
        ),
        (
            BEFORE_XML,
            {"enabled": None, "expand_hf": None, "process_0": "", "process_1": "", "post_bauer_enabled": None},
        ),
    ],
    ids=["a whole matrix", "a matrix that leaves things out", "no matrix at all"],
)
async def test_mac_preset_load_fills_the_matrix_form_from_the_preset_alone(
    start_mac: StartMac, preset: bytes, expected: dict[str, str | None]
) -> None:
    side = MatrixSide(page=LOUD_PAGE, leaves=[Left(preset)])
    mac = await loaded(await holding(start_mac(LOUD, before=LOUD, matrix=side), Lounge=preset))
    assert {name: matrix_fields(mac).get(name) for name in expected} == expected


async def test_mac_preset_load_sends_the_presets_rows_while_a_matrix_profile_plays(start_mac: StartMac) -> None:
    before = with_profile("Night", *OTHER)
    page = matrix_page(*OTHER, active="Night")
    side = MatrixSide(page=page, leaves=[Left(LOUNGE)], control={"matrix_profile": "Night"})
    mac = await loaded(await holding(start_mac(before, before=before, matrix=side), Lounge=LOUNGE))
    assert [matrix_fields(mac)[f"process_{at}"] for at in range(2)] == [EQ[0]["process"], EQ[1]["process"]]


@pytest.mark.parametrize(
    ("preset", "left", "page", "active"),
    [
        (LOUNGE, LOUNGE, MATRIX_PAGE, "Lounge"),
        (LOUNGE, BEFORE_XML, MATRIX_PAGE, None),
        (LOUNGE, LOUNGE.replace(b'level="6"', b'level="4.5"'), MATRIX_PAGE, None),
        (with_matrix(*EQ, *rows_of("b2:x"), enabled="1"), with_matrix(*EQ, enabled="1"), MATRIX_PAGE, "Lounge"),
        (with_matrix(*EQ, enabled="1"), with_matrix(*EQ, row(5, 5), enabled="1"), matrix_page(*EQ, *EQ), "Lounge"),
        (saved(LOUNGE, pipelines="4"), saved(LOUNGE, pipelines="4"), MATRIX_PAGE, None),
    ],
    ids=[
        "every value",
        "none of its values",
        "another crossfeed level",
        "a table longer than its pipelines",
        "a file with a row past its pipelines",
        "a page with too few rows",
    ],
)
async def test_mac_preset_load_is_active_only_when_the_file_holds_its_matrix_as_far_as_it_plays(
    start_mac: StartMac, preset: bytes, left: bytes, page: str, active: str | None
) -> None:
    before = saved(BEFORE_XML, pipelines="4") if b'pipelines="4"' in preset else BEFORE_XML
    side = MatrixSide(page=page, leaves=[Left(left)])
    mac = await holding(start_mac(before, before=before, matrix=side), active="Attic", Attic=OFF, Lounge=preset)
    assert (await loaded(mac)).manager.presetops.store.active == active


async def test_mac_preset_load_never_posts_a_table_the_page_has_too_few_rows_for(start_mac: StartMac) -> None:
    preset = with_matrix(*EQ, *EQ, xml=saved(BEFORE_XML, pipelines="4"), enabled="1")
    before = saved(BEFORE_XML, pipelines="4")
    mac = await loaded(await holding(start_mac(before, before=before), Lounge=preset))
    assert forms(mac) == [("/config", False)]


async def test_mac_preset_load_that_cannot_reach_the_matrix_page_leaves_no_preset_active(start_mac: StartMac) -> None:
    side = MatrixSide(page_after_config="")
    mac = await holding(start_mac(matrix=side), active="Attic", Attic=OFF, Lounge=LOUNGE)
    await loaded(mac)
    assert (forms(mac), mac.manager.presetops.store.active) == ([("/config", False)], None)


async def test_mac_preset_load_sends_no_parked_upload(start_mac: StartMac) -> None:
    mac = await holding(start_mac(matrix=MatrixSide(leaves=[Left(LOUNGE)])), Lounge=LOUNGE)
    mac.manager.presetops.park_filter("room.wav", minimal_wave())
    await loaded(mac)
    assert {data for parts in mac.daemon.sent("/matrix")[0].files.values() for _, data in parts} == {b""}
