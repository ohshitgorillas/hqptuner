"""HQPlayer's own entry for the active preset, after a Mac apply was auto-saved into that preset.

Elsewhere the entry rides the restore an apply makes. A Mac apply makes none, so the daemon is asked to save the entry
itself, and only after a write that went through its ``/config`` or ``/matrix`` form.
"""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

import pytest
from fake_mac_http import BEFORE_XML
from mac_pages import listing
from mac_preset_rig import MacApi, mac_api
from mac_rig import saved

#: The running config with the staged edit, and the rate family every config write pins.
PAUSED = saved(BEFORE_XML, quick_pause="1", auto_family="1")
THREADED = saved(BEFORE_XML, multicore="1")
LOUNGE = saved(BEFORE_XML, fft_size="4096")
LISTED = (listing("Lounge"),)
SAVE = ("/config/profile/save", "Lounge")

Write = Callable[[MacApi], dict[str, Any]]


def staged_apply(api: MacApi, **body: object) -> dict[str, Any]:
    """The answer to an apply of one staged ``/config`` edit."""
    api.stage(quick_pause="1")
    return api.post("/api/config/apply", **body)


def engine_apply(api: MacApi) -> dict[str, Any]:
    return api.post("/api/engine", overrides={"multicore": "1"})


def live_write(api: MacApi) -> dict[str, Any]:
    return api.post("/api/config/live", fields={"filter": "25"})


def live_preset(api: MacApi) -> dict[str, Any]:
    return api.post("/api/livepresets/warm/apply")


def plain_switch(api: MacApi) -> dict[str, Any]:
    return api.post("/api/config/apply", switch_to="Lounge")


def save_into_another(api: MacApi) -> dict[str, Any]:
    return staged_apply(api, save={"name": "Den"})


def unarmed_apply(api: MacApi) -> dict[str, Any]:
    api.store.set_autosave(enabled=False)
    return staged_apply(api)


def in_order(api: MacApi) -> list[tuple[str, str]]:
    """The posts the daemon was sent, each with the profile it names; a repeated ``/config`` pass counts once."""
    sent = [(post.path, post.fields.get("profile_name", post.fields.get("profile", ""))) for post in api.daemon.posts]
    return [post for i, post in enumerate(sent) if post[0] != "/config" or post not in sent[:i]]


@pytest.mark.parametrize(
    ("write", "left", "after", "posts"),
    [
        (staged_apply, PAUSED, LISTED, [("/config", ""), SAVE]),
        (engine_apply, THREADED, LISTED, [("/config", ""), SAVE]),
        (engine_apply, BEFORE_XML, LISTED, [("/config", "")]),
        (staged_apply, BEFORE_XML, LISTED, [("/config", "")]),
        (plain_switch, LOUNGE, LISTED, [("/config", ""), SAVE]),
        (save_into_another, PAUSED, (listing("Den"),), [("/config", ""), ("/config/profile/save", "Den")]),
        (unarmed_apply, PAUSED, LISTED, [("/config", "")]),
        (live_write, BEFORE_XML, LISTED, []),
        (live_preset, BEFORE_XML, LISTED, []),
    ],
    ids=[
        "a staged edit",
        "engine attributes",
        "engine attributes that did not land",
        "a staged edit that did not land",
        "a switch, by its load alone",
        "a save into another preset, by that save alone",
        "auto-save off",
        "a live write",
        "a live preset",
    ],
)
def test_mac_auto_save_refreshes_hqplayers_entry_once_and_only_after_a_landed_form_write(
    tmp_path: Path, write: Write, left: bytes, after: Sequence[str], posts: list[tuple[str, str]]
) -> None:
    with mac_api(tmp_path, left, page=listing(), profile_pages=after, active="Lounge", Lounge=LOUNGE) as api:
        write(api)
        assert in_order(api) == posts


@pytest.mark.parametrize(
    ("write", "after", "warned"),
    [
        (staged_apply, listing("Lounge"), False),
        (staged_apply, listing(), True),
        (engine_apply, listing("Lounge"), False),
        (engine_apply, listing(), True),
    ],
    ids=["staged, shown", "staged, never shown", "engine, shown", "engine, never shown"],
)
def test_mac_auto_save_warns_of_an_entry_that_never_shows(
    tmp_path: Path, write: Write, after: str, *, warned: bool
) -> None:
    left = PAUSED if write is staged_apply else THREADED
    with mac_api(tmp_path, left, page=listing(), profile_pages=[after], active="Lounge", Lounge=LOUNGE) as api:
        answer = write(api)
    assert (answer["autosaved"]["name"], answer["autosaved"]["warning"] is not None) == ("Lounge", warned)


def test_mac_auto_save_stands_where_its_entry_never_shows(tmp_path: Path) -> None:
    with mac_api(tmp_path, PAUSED, page=listing(), profile_pages=[listing()], active="Lounge", Lounge=LOUNGE) as api:
        staged_apply(api)
        assert b'quick_pause="1"' in api.store.read("Lounge")
