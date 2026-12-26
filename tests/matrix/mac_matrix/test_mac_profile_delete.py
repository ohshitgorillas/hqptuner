"""A matrix profile staged for deletion on a Mac goes through ``/matrix/delete``, proven by the page's profile list.

The captured file holds two profiles, "Default" and "Mch-to-Stereo mixdown", and the captured page lists both. The
daemon keeps its profiles in memory: its file goes on holding one it has dropped.
"""

import json

import pytest
from audit_records import last
from fake_mac_http import BEFORE_XML, Left, Pages
from mac_matrix_files import listing, matrix_page, row, rows_of, with_matrix, with_profile
from mac_rig import MacRig, MatrixSide, StartMac, saved

from hqptuner.api.routes.matrix.matrix import matrix
from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged

STOCK = "Mch-to-Stereo mixdown"
BOTH = listing("Default", STOCK)
EMPTY = listing()
WITHOUT_STOCK = listing("Default")
#: The captured file with no profile in it.
BARE = BEFORE_XML[: BEFORE_XML.index(b"<matrix_profile")] + BEFORE_XML[BEFORE_XML.index(b"</engine>") :]
CROSSFEED = {"post_bauer_enabled": "1"}
CROSSFED = with_matrix(*rows_of("", ""), plugins='<plugin enabled="1" type="bauer"/>')


def delete(name: str) -> dict[str, str]:
    return {"matrix_profile_delete": json.dumps({"name": name, "presets": []})}


def leaving(page: Pages, first: Pages = BOTH) -> MatrixSide:
    """A daemon whose delete post leaves ``page``, its page before that being ``first``."""
    return MatrixSide(page=first, leaves=[Left(page=page)])


async def test_mac_profile_delete_is_the_only_post(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=leaving(WITHOUT_STOCK))
    result = await restore.apply(mac.manager, delete(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/delete"])


async def test_mac_profile_delete_posts_the_whole_form_naming_the_profile(start_mac: StartMac) -> None:
    before = with_matrix(row(1, 0, "-3"), row(0, 1))
    mac = await start_mac(before=before, matrix=leaving(WITHOUT_STOCK))
    await restore.apply(mac.manager, delete(STOCK))
    post = mac.daemon.posts[0]
    named = {name: post.fields[name] for name in ("profile", "gain_0", "post_loudness_hightype")}
    assert (post.multipart, named, set(post.files)) == (
        True,
        {"profile": STOCK, "gain_0": "-3", "post_loudness_hightype": "hshelf"},
        {"import", "filter_0", "filter_1"},
    )


@pytest.mark.parametrize(
    ("page", "outcome"),
    [
        (BOTH, RestoreOutcome.UNCONVERGED),
        (EMPTY, RestoreOutcome.UNCONVERGED),
        ({0: EMPTY, 3: WITHOUT_STOCK}, RestoreOutcome.APPLIED),
        ({0: "", 3: WITHOUT_STOCK}, RestoreOutcome.APPLIED),
    ],
    ids=[
        "still listed",
        "nothing listed, as just after a restart",
        "nothing listed, then the other profile",
        "no page served, then the other profile",
    ],
)
async def test_mac_profile_delete_lands_only_once_the_page_lists_the_other_profile_without_it(
    start_mac: StartMac, page: Pages, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(matrix=leaving(page))
    assert (await restore.apply(mac.manager, delete(STOCK))).outcome is outcome


async def test_mac_profile_delete_that_never_shows_is_reported_under_the_profile_list(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=leaving(BOTH))
    result = await restore.apply(mac.manager, delete(STOCK))
    assert isinstance(result, RestoreUnconverged)
    assert list(result.diff) == ["matrix_profiles"]


async def test_mac_profile_delete_lands_beside_a_profile_the_daemon_dropped_and_its_file_kept(
    start_mac: StartMac,
) -> None:
    side = MatrixSide(leaves=[Left(page=WITHOUT_STOCK), Left(page=EMPTY)])
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, delete(STOCK))
    mac.manager.readings.state = None
    result = await restore.apply(mac.manager, delete("Default"))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix/delete"] * 2)


@pytest.mark.parametrize(
    ("page", "outcome"),
    [(EMPTY, RestoreOutcome.APPLIED), ({0: EMPTY, 1.5: listing("Night")}, RestoreOutcome.UNCONVERGED)],
    ids=["missing from every read", "missing from one read"],
)
async def test_mac_profile_delete_of_the_only_listed_one_needs_more_than_one_empty_read(
    start_mac: StartMac, page: Pages, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(matrix=leaving(page, first=listing("Night")))
    assert (await restore.apply(mac.manager, delete("Night"))).outcome is outcome


async def test_mac_profile_delete_of_one_the_page_does_not_list_is_applied_with_no_post(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(page=WITHOUT_STOCK))
    result = await restore.apply(mac.manager, delete(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, [])


@pytest.mark.parametrize(
    ("first", "posts", "outcome"),
    [
        ({0: EMPTY, 3: BOTH}, ["/matrix/delete"], RestoreOutcome.APPLIED),
        (EMPTY, [], RestoreOutcome.UNCONVERGED),
    ],
    ids=["listed after a while", "never listed"],
)
async def test_mac_profile_delete_waits_for_a_list_that_starts_out_empty(
    start_mac: StartMac, first: Pages, posts: list[str], outcome: RestoreOutcome
) -> None:
    mac = await start_mac(matrix=leaving(WITHOUT_STOCK, first=first))
    result = await restore.apply(mac.manager, delete(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (outcome, posts)


async def test_mac_profile_delete_takes_an_empty_list_for_settled_when_the_file_holds_no_profile(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(before=BARE, matrix=MatrixSide(page=EMPTY))
    result = await restore.apply(mac.manager, delete(STOCK))
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, [])


async def test_mac_profile_delete_goes_after_the_matrix_form(start_mac: StartMac) -> None:
    side = MatrixSide(leaves=[Left(CROSSFED), Left(page=WITHOUT_STOCK)])
    mac = await start_mac(matrix=side)
    result = await restore.apply(mac.manager, {**CROSSFEED, **delete(STOCK)})
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/matrix", "/matrix/delete"])


@pytest.mark.parametrize(
    ("page", "posts"),
    [
        ({0: EMPTY, 9: BOTH}, 1),
        ({0: listing("Default")}, 0),
    ],
    ids=["registered again after a while", "one of them never registered"],
)
async def test_mac_profile_delete_waits_for_the_files_profiles_after_the_matrix_form_restarted_the_daemon(
    start_mac: StartMac, page: Pages, posts: int
) -> None:
    side = MatrixSide(leaves=[Left(CROSSFED, page), Left(page=WITHOUT_STOCK)], window=12.0)
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, {**CROSSFEED, **delete(STOCK)})
    assert len(mac.daemon.sent("/matrix/delete")) == posts


async def test_mac_profile_delete_is_sent_again_for_a_profile_the_daemon_restarted_with(start_mac: StartMac) -> None:
    only = with_profile("Night", *rows_of("", ""), xml=BARE)
    crossfed = with_matrix(*rows_of("", ""), xml=only, plugins='<plugin enabled="1" type="bauer"/>')
    restarting: Pages = {0: EMPTY, 9: listing("Night")}
    side = MatrixSide(
        page=listing("Night"), leaves=[Left(page=EMPTY), Left(crossfed, restarting), Left(page=EMPTY)], window=15.0
    )
    mac = await start_mac(before=only, matrix=side)
    await restore.apply(mac.manager, delete("Night"))
    mac.daemon.matrix_page = listing("Night")
    mac.manager.readings.state = None
    result = await restore.apply(mac.manager, {**CROSSFEED, **delete("Night")})
    assert (result.outcome, mac.daemon.paths()[1:]) == (RestoreOutcome.APPLIED, ["/matrix", "/matrix/delete"])


async def test_mac_profile_delete_alone_sends_the_config_form_first_for_a_filter_changed_live(
    start_mac: StartMac,
) -> None:
    side = MatrixSide(leaves=[Left(page=WITHOUT_STOCK)], control={"filter1x": "45"}, keeps_live=True)
    mac = await start_mac(saved(BEFORE_XML, auto_family="1"), matrix=side)
    await restore.apply(mac.manager, delete(STOCK))
    paths = mac.daemon.paths()
    assert (paths[0], paths[-1], mac.daemon.bodies()[0]["filter1x"]) == ("/config", "/matrix/delete", "10")


async def test_mac_profile_delete_is_audited_against_the_running_config(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=leaving(WITHOUT_STOCK))
    await restore.apply(mac.manager, delete(STOCK))
    record = last(mac.audit_log, "profile.delete")
    assert {key: record[key] for key in ("name", "target", "found")} == {
        "name": STOCK,
        "target": "config",
        "found": True,
    }


def file_profiles(mac: MacRig) -> list[str]:
    """The profiles ``GET /api/matrix`` gives the picker from the config file."""
    return sorted(matrix(mac.manager).data.file_profiles)


@pytest.mark.parametrize(
    ("platform", "shown"), [("Mac", ["Default"]), ("Linux", ["Default", STOCK])], ids=["mac", "linux"]
)
async def test_mac_profile_delete_leaves_no_file_profile_the_daemon_does_not_list(
    start_mac: StartMac, platform: str, shown: list[str]
) -> None:
    mac = await start_mac(platform=platform, matrix=MatrixSide(control={"_profile_names": "Default"}))
    held: dict[str, dict[str, object]] = {name: {"rows": [], "post": {}} for name in ("Default", STOCK)}
    mac.manager.readings.file_config = {"matrix_profiles": json.dumps(held)}
    assert file_profiles(mac) == shown


async def test_mac_profile_delete_of_the_only_listed_one_takes_it_out_of_the_file_profiles(start_mac: StartMac) -> None:
    side = MatrixSide(page=WITHOUT_STOCK, leaves=[Left(page=EMPTY)], control={"_profile_names": ""})
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, delete("Default"))
    assert file_profiles(mac) == [STOCK]


async def test_mac_profile_delete_is_filled_from_the_profile_that_is_playing(start_mac: StartMac) -> None:
    page = listing("Default", STOCK, page=matrix_page(row(0, 1, "-1.5"), row(1, 0), active="Default"))
    side = MatrixSide(page=page, leaves=[Left(page=WITHOUT_STOCK)], control={"matrix_profile": "Default"})
    mac = await start_mac(matrix=side)
    await restore.apply(mac.manager, delete(STOCK))
    assert mac.daemon.posts[0].fields["gain_0"] == "-1.5"
