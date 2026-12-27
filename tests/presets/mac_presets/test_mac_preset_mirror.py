"""A preset saved on a Mac daemon is put into HQPlayer's own profile list through ``/config/profile/*``.

``profile/save`` over a name HQPlayer already lists does nothing under a 200, so the old entry has to go first.
"""

import pytest
from fake_mac_http import BEFORE_XML
from mac_pages import listing
from mac_rig import MacRig, StartMac

from hqptuner.presets.presetlane import MirrorOutcome

SAVE = ("/config/profile/save", {"profile_name": "Lounge"})
DELETE = ("/config/profile/delete", {"profile": "Lounge"})


def posted(mac: MacRig) -> list[tuple[str, dict[str, str]]]:
    """Every post the daemon was sent, with its fields."""
    return [(post.path, post.fields) for post in mac.daemon.posts]


@pytest.mark.parametrize(
    ("page", "after", "posts"),
    [
        (listing("Attic"), [listing("Attic", "Lounge")], [SAVE]),
        (listing("Attic", "Lounge"), [listing("Attic"), listing("Attic", "Lounge")], [DELETE, SAVE]),
    ],
    ids=["a new name", "a listed name"],
)
async def test_mac_preset_mirror_posts_a_save_and_first_a_delete_where_the_name_is_listed(
    start_mac: StartMac, page: str, after: list[str], posts: list[tuple[str, dict[str, str]]]
) -> None:
    mac = await start_mac(page=page, profile_pages=after)
    await mac.manager.presetops.save_preset("Lounge")
    assert posted(mac) == posts


async def test_mac_preset_mirror_goes_by_the_daemons_list_and_not_by_the_stored_presets(start_mac: StartMac) -> None:
    mac = await start_mac(page=listing("Attic"), profile_pages=[listing("Lounge")])
    mac.manager.presetops.store.save("Lounge", BEFORE_XML)
    await mac.manager.presetops.save_preset("Lounge")
    assert posted(mac) == [SAVE]


async def test_mac_preset_mirror_sends_no_save_while_the_old_entry_is_still_listed(start_mac: StartMac) -> None:
    mac = await start_mac(page=listing("Lounge"))
    await mac.manager.presetops.save_preset("Lounge")
    assert posted(mac) == [DELETE]


@pytest.mark.parametrize(
    ("page", "after", "outcome"),
    [
        (listing(), [listing("Lounge")], MirrorOutcome.LANDED),
        (listing("Lounge"), [listing(), listing("Lounge")], MirrorOutcome.LANDED),
        (listing("Lounge"), [listing("Lounge")], MirrorOutcome.NOT_LANDED),
        (listing(), [listing()], MirrorOutcome.NOT_LANDED),
        (listing("Lounge"), [listing(), listing()], MirrorOutcome.NOT_LANDED),
        ("<html></html>", [listing("Lounge")], MirrorOutcome.NOT_LANDED),
    ],
    ids=["saved", "deleted and saved", "never deleted", "never saved", "deleted, never saved", "a page with no list"],
)
async def test_mac_preset_mirror_lands_only_when_the_page_lists_the_name_this_save_put_there(
    start_mac: StartMac, page: str, after: list[str], outcome: MirrorOutcome
) -> None:
    mac = await start_mac(page=page, profile_pages=after)
    assert (await mac.manager.presetops.save_preset("Lounge")).mirror is outcome


async def test_mac_preset_mirror_that_does_not_land_leaves_the_preset_stored(start_mac: StartMac) -> None:
    mac = await start_mac(page=listing("Lounge"))
    await mac.manager.presetops.save_preset("Lounge")
    assert mac.manager.presetops.store.names() == ["Lounge"]


@pytest.mark.parametrize("status", [401, 503])
async def test_mac_preset_mirror_rides_out_a_page_refused_after_the_delete(start_mac: StartMac, status: int) -> None:
    mac = await start_mac(page=listing("Lounge"), profile_pages=[listing(), listing("Lounge")])
    mac.daemon.refusals = [status, status, status]
    assert (await mac.manager.presetops.save_preset("Lounge")).mirror is MirrorOutcome.LANDED


async def test_mac_preset_mirror_takes_a_refusal_after_the_delete_for_no_verdict_on_the_password(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(page=listing("Lounge"), profile_pages=[listing(), listing("Lounge")])
    mac.daemon.refusals = [401] * 99
    await mac.manager.presetops.save_preset("Lounge")
    assert mac.manager.require_http().credentials_ok is True


@pytest.mark.parametrize(
    ("page", "after", "answers", "posts"),
    [
        (listing(), [listing("Lounge")], [503], [SAVE]),
        (listing("Lounge"), [listing(), listing("Lounge")], [503, 503], [DELETE, SAVE]),
        (listing(), [listing(), listing("Lounge")], [503], [SAVE, SAVE]),
    ],
    ids=["a save that was taken", "a delete and a save that were taken", "a save that was not taken"],
)
async def test_mac_preset_mirror_repeats_a_post_whose_answer_was_lost_only_when_the_page_shows_it_was_not_taken(
    start_mac: StartMac,
    page: str,
    after: list[str],
    answers: list[int],
    posts: list[tuple[str, dict[str, str]]],
) -> None:
    mac = await start_mac(page=page, profile_pages=after)
    mac.daemon.profile_answers = answers
    await mac.manager.presetops.save_preset("Lounge")
    assert posted(mac) == posts
