"""A matrix profile staged for saving on a Mac goes through ``/matrix/save``, which does nothing to a name in use.

The captured file and page both hold two profiles, "Default" and "Mch-to-Stereo mixdown".
"""

import json

import pytest
from audit_records import last
from fake_mac_http import BEFORE_XML, Left, Pages
from mac_matrix_files import Row, listing, matrix_page, row, rows_of, with_matrix, with_profile
from mac_rig import MatrixSide, StartMac

from hqptuner.api.routes.matrix.matrix import matrix
from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged

STOCK = "Mch-to-Stereo mixdown"
BOTH = listing("Default", STOCK)
EMPTY = listing()
WITHOUT_STOCK = listing("Default")
#: What the user is looking at when they save, at gains no file or page here holds.
ROWS = [row(0, 1, "-1.5"), row(1, 0, "-1.6")]
#: A table with a third row, which the captured two-row page has no place for.
TOO_LONG = [*ROWS, row(0, 1, "-9")]
CROSSFEED = {"post_bauer_enabled": "1"}
CROSSFED = with_matrix(*rows_of("", ""), plugins='<plugin enabled="1" type="bauer"/>')


def save(name: str, *rows: Row) -> dict[str, str]:
    return {"matrix_profile_save": json.dumps({"name": name, "rows": list(rows or ROWS)})}


def delete(name: str) -> dict[str, str]:
    return {"matrix_profile_delete": json.dumps({"name": name, "presets": []})}


async def test_mac_profile_save_of_a_new_name_is_the_only_post(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(page=listing("Default", STOCK, "Night"))]))
    result = await restore.apply(mac.manager, save("Night"))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/save"])


async def test_mac_profile_save_carries_the_rows_of_the_save_and_the_running_post_processing(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(before=CROSSFED, matrix=MatrixSide(leaves=[Left(page=listing(STOCK, "Night"))]))
    await restore.apply(mac.manager, save("Night"))
    sent = mac.daemon.posts[0].fields
    assert {name: sent.get(name) for name in ("profile", "gain_0", "mixdown_0", "gain_1", "post_bauer_enabled")} == {
        "profile": "Night",
        "gain_0": "-1.5",
        "mixdown_0": "1",
        "gain_1": "-1.6",
        "post_bauer_enabled": "1",
    }


async def test_mac_profile_save_over_a_name_deletes_it_first(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(page=WITHOUT_STOCK), Left(page=BOTH)]))
    result = await restore.apply(mac.manager, save(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/delete", "/matrix/save"])


async def test_mac_profile_save_is_not_sent_while_the_name_is_still_listed(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(page=BOTH)]))
    result = await restore.apply(mac.manager, save(STOCK))
    assert (result.outcome, set(mac.daemon.paths())) == (RestoreOutcome.UNCONVERGED, {"/matrix/delete"})


async def test_mac_profile_save_under_another_name_deletes_the_old_one_first(start_mac: StartMac) -> None:
    side = MatrixSide(leaves=[Left(page=WITHOUT_STOCK), Left(page=listing("Default", "Night"))])
    mac = await start_mac(matrix=side)
    result = await restore.apply(mac.manager, {**save("Night"), **delete(STOCK)})
    posts = [(post.path, post.fields["profile"]) for post in mac.daemon.posts]
    assert (result.outcome, posts) == (
        RestoreOutcome.APPLIED,
        [("/matrix/delete", STOCK), ("/matrix/save", "Night")],
    )


async def test_mac_profile_save_over_a_name_waits_for_a_list_that_starts_out_empty(start_mac: StartMac) -> None:
    side = MatrixSide(page={0: EMPTY, 3: BOTH}, leaves=[Left(page=WITHOUT_STOCK), Left(page=BOTH)])
    mac = await start_mac(matrix=side)
    result = await restore.apply(mac.manager, save(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/delete", "/matrix/save"])


async def test_mac_profile_save_goes_after_the_matrix_form(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED), Left(page=listing("Default", STOCK, "Night"))]))
    result = await restore.apply(mac.manager, {**save("Night"), **CROSSFEED})
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix", "/matrix/save"])


@pytest.mark.parametrize(
    "edits",
    [save(STOCK, *TOO_LONG), save("Night", *TOO_LONG), {**save("Night", *TOO_LONG), **delete(STOCK)}],
    ids=["over a name", "under a new one", "in place of a deleted one"],
)
async def test_mac_profile_save_the_form_cannot_say_costs_no_stored_profile(
    start_mac: StartMac, edits: dict[str, str]
) -> None:
    mac = await start_mac(matrix=MatrixSide())
    result = await restore.apply(mac.manager, edits)
    assert isinstance(result, RestoreUnconverged)
    assert (list(result.diff), mac.daemon.paths()) == (["matrix_profiles"], [])


@pytest.mark.parametrize(
    ("page", "outcome"),
    [
        (listing("Default", STOCK), RestoreOutcome.UNCONVERGED),
        ({0: "", 3: listing("Default", STOCK, "Night")}, RestoreOutcome.APPLIED),
    ],
    ids=["never", "once the page is served again"],
)
async def test_mac_profile_save_lands_only_once_the_page_lists_the_name(
    start_mac: StartMac, page: Pages, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(page=page)]))
    assert (await restore.apply(mac.manager, save("Night"))).outcome is outcome


async def test_mac_profile_save_never_listed_is_reported_under_the_profile_list(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(page=BOTH)]))
    result = await restore.apply(mac.manager, save("Night"))
    assert isinstance(result, RestoreUnconverged)
    assert list(result.diff) == ["matrix_profiles"]


async def test_mac_profile_save_of_a_profile_whose_list_never_comes_is_not_sent(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(page=EMPTY))
    result = await restore.apply(mac.manager, save("Night"))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.UNCONVERGED, [])


async def test_mac_profile_save_over_a_name_lands_beside_one_the_daemon_dropped_and_its_file_kept(
    start_mac: StartMac,
) -> None:
    listed = listing("Default", STOCK)
    before = with_profile("Dropped", *rows_of("", ""), xml=BEFORE_XML)
    side = MatrixSide(page=listed, leaves=[Left(page=WITHOUT_STOCK), Left(page=listed)])
    mac = await start_mac(before=before, matrix=side)
    result = await restore.apply(mac.manager, save(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/delete", "/matrix/save"])


async def test_mac_profile_save_sent_again_does_not_delete_again(start_mac: StartMac) -> None:
    side = MatrixSide(leaves=[Left(page=WITHOUT_STOCK), Left(), Left(page=BOTH)])
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, save(STOCK))
    assert mac.daemon.paths() == ["/matrix/delete", "/matrix/save", "/matrix/save"]


@pytest.mark.parametrize(
    ("page", "shown"), [(BOTH, ["Default", STOCK]), (WITHOUT_STOCK, ["Default"])], ids=["landed", "never listed"]
)
async def test_mac_profile_save_over_a_name_shows_it_among_the_files_profiles_only_once_it_landed(
    start_mac: StartMac, page: str, shown: list[str]
) -> None:
    side = MatrixSide(leaves=[Left(page=WITHOUT_STOCK), Left(page=page)], control={"_profile_names": ""})
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, save(STOCK))
    assert sorted(matrix(mac.manager).data.file_profiles) == shown


@pytest.mark.parametrize(("name", "replaced"), [(STOCK, True), ("Night", False)], ids=["over a name", "a new one"])
async def test_mac_profile_save_is_audited_against_the_running_config(
    start_mac: StartMac, name: str, *, replaced: bool
) -> None:
    left = [Left(page=WITHOUT_STOCK), Left(page=BOTH)] if replaced else [Left(page=listing("Default", STOCK, "Night"))]
    mac = await start_mac(matrix=MatrixSide(leaves=left))
    await restore.apply(mac.manager, save(name))
    record = last(mac.audit_log, "profile.write")
    assert {key: record.get(key) for key in ("name", "target", "replaced")} == {
        "name": name,
        "target": "config",
        "replaced": replaced,
    }


async def test_mac_profile_save_leaves_the_rows_past_it_unset(start_mac: StartMac) -> None:
    page = listing(STOCK, page=matrix_page(*rows_of("", "a.wav")))
    mac = await start_mac(matrix=MatrixSide(page=page, leaves=[Left(page=listing(STOCK, "Night"))]))
    await restore.apply(mac.manager, save("Night", row(0, 0, "-4")))
    sent = mac.daemon.posts[0].fields
    assert (sent["gain_0"], sent["source_1"], sent["process_1"]) == ("-4", "1", "")
