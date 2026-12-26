"""A staged edit the Mac ``/config`` form has no place for is reported as not landed, and never costs a restart."""

import pytest
from fake_mac_http import BEFORE_XML

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.readback import Diff
from hqptuner.lanes.http.restore import RestoreConverged, RestoreOutcome, RestoreResult, RestoreUnconverged
from mac_config.conftest import StartMac, saved

PINNED = saved(BEFORE_XML, auto_family="1")
#: Fixed volume at -6 dB, a level the page's one box cannot say.
LOW = saved(BEFORE_XML, volume_fixed="2")
LOW_PINNED = saved(LOW, auto_family="1")


def _diff(result: RestoreResult) -> Diff | None:
    """What a report says did not land: nothing for a converged one, None for a report of any other kind."""
    if isinstance(result, RestoreConverged):
        return {}
    return result.diff if isinstance(result, RestoreUnconverged) else None


@pytest.mark.parametrize(
    ("staged", "before", "written", "diff"),
    [
        (
            {"quick_pause": "1", "matrix_enabled": "1"},
            BEFORE_XML,
            saved(PINNED, quick_pause="1"),
            {"matrix_enabled": {"want": "1", "got": None}},
        ),
        (
            {"quick_pause": "1", "alsa_bits": "24"},
            BEFORE_XML,
            saved(PINNED, quick_pause="1"),
            {"alsa_bits": {"want": "24", "got": None}},
        ),
        (
            {"quick_pause": "1", "volume_fixed": "2"},
            BEFORE_XML,
            saved(PINNED, quick_pause="1"),
            {"volume_fixed": {"want": "2", "got": "-3"}},
        ),
        ({"volume_fixed": "1"}, LOW, LOW_PINNED, {"volume_fixed": {"want": "1", "got": "2"}}),
        (
            {"quick_pause": "1"},
            LOW,
            saved(PINNED, quick_pause="1", volume_fixed="1"),
            {"volume_fixed": {"want": "2", "got": "1"}},
        ),
        ({"quick_pause": "1", "volume_fixed": "2"}, LOW, saved(LOW_PINNED, quick_pause="1"), {}),
    ],
    ids=[
        "matrix field",
        "alsa field",
        "fixed volume at -6 dB",
        "fixed volume at -3 dB over a stored -6 dB",
        "a stored -6 dB nobody staged",
        "already in the file",
    ],
)
async def test_mac_form_absent_edits_are_the_ones_reported_after_a_single_post(
    start_mac: StartMac, staged: dict[str, str], before: bytes, written: bytes, diff: Diff
) -> None:
    mac = await start_mac(written, before=before)
    result = await restore.apply(mac.manager, staged)
    assert (_diff(result), mac.daemon.paths()) == (diff, ["/config"])


@pytest.mark.parametrize(
    ("staged", "posts"),
    [
        ({"matrix_enabled": "1"}, []),
        ({"volume_fixed": "2"}, []),
        ({"matrix_enabled": "1", "quick_pause": "1"}, ["/config"]),
    ],
    ids=["matrix field alone", "fixed volume at -6 dB alone", "beside a field the form has"],
)
async def test_mac_form_absent_edits_alone_send_no_post(
    start_mac: StartMac, staged: dict[str, str], posts: list[str]
) -> None:
    mac = await start_mac(saved(PINNED, quick_pause="1"))
    await restore.apply(mac.manager, staged)
    assert mac.daemon.paths() == posts


@pytest.mark.parametrize(
    ("before", "outcome"),
    [(BEFORE_XML, RestoreOutcome.UNCONVERGED), (LOW, RestoreOutcome.APPLIED)],
    ids=["another level in the file", "the staged level in the file"],
)
async def test_mac_form_absent_edit_alone_is_judged_against_the_file_as_it_stands(
    start_mac: StartMac, before: bytes, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(before=before)
    assert (await restore.apply(mac.manager, {"volume_fixed": "2"})).outcome is outcome


@pytest.mark.parametrize(
    ("staged", "reconnects"),
    [({"matrix_enabled": "1"}, 0), ({"quick_pause": "1"}, 1)],
    ids=["nothing posted", "posted"],
)
async def test_mac_form_absent_edit_alone_drops_no_connection(
    start_mac: StartMac, staged: dict[str, str], reconnects: int
) -> None:
    mac = await start_mac(saved(PINNED, quick_pause="1"))
    before = mac.manager.connects
    await restore.apply(mac.manager, staged)
    assert mac.manager.connects - before == reconnects


@pytest.mark.parametrize(
    ("before", "box"),
    [(BEFORE_XML, "1"), (saved(BEFORE_XML, volume_fixed="0"), None)],
    ids=["on in the file", "off in the file"],
)
async def test_mac_form_absent_fixed_volume_level_leaves_the_box_as_the_file_has_it(
    start_mac: StartMac, before: bytes, box: str | None
) -> None:
    mac = await start_mac(saved(before, auto_family="1", quick_pause="1"), before=before)
    await restore.apply(mac.manager, {"quick_pause": "1", "volume_fixed": "2"})
    assert mac.daemon.bodies()[0].get("volume_fixed") == box


async def test_mac_form_absent_edit_does_not_stop_the_retry_of_one_the_form_has(start_mac: StartMac) -> None:
    mac = await start_mac(PINNED, saved(PINNED, quick_pause="1"))
    result = await restore.apply(mac.manager, {"quick_pause": "1", "matrix_enabled": "1"})
    assert (_diff(result), len(mac.daemon.paths())) == ({"matrix_enabled": {"want": "1", "got": None}}, 2)


#: Fixed volume on at -9 dB, a level the page does not render, and no headroom level.
FIXED = saved(BEFORE_XML, volume_fixed="0").replace(b'<!--<fixed volume="-3"/>-->', b'<fixed volume="-9"/>')
FIXED_PINNED = saved(FIXED, auto_family="1")
#: What picking -6 dB of automatic headroom stages: that level, and the fixed volume it takes over from switched off.
HEADROOM = {"volume_fixed": "2", "fixed_volume_enabled": "0"}


@pytest.mark.parametrize(
    ("staged", "posted"),
    [
        ({"quick_pause": "1", **HEADROOM}, ("1", "-9")),
        ({"quick_pause": "1", **HEADROOM, "fixed_volume": "-4"}, ("1", "-9")),
        ({"quick_pause": "1", "fixed_volume_enabled": "0"}, (None, "-9")),
        ({"quick_pause": "1", "fixed_volume_enabled": "0", "volume_fixed": "1"}, (None, "-9")),
    ],
    ids=["-6 dB in its place", "a level staged too", "switched off alone", "-3 dB in its place"],
)
async def test_mac_form_absent_headroom_level_leaves_the_running_fixed_volume_on(
    start_mac: StartMac, staged: dict[str, str], posted: tuple[str | None, str]
) -> None:
    mac = await start_mac(saved(FIXED_PINNED, quick_pause="1"), before=FIXED)
    await restore.apply(mac.manager, staged)
    body = mac.daemon.bodies()[0]
    assert (body.get("fixed_volume_enabled"), body["fixed_volume"]) == posted


async def test_mac_form_absent_headroom_level_is_reported_with_the_fixed_volume_it_kept_on(start_mac: StartMac) -> None:
    mac = await start_mac(saved(FIXED_PINNED, quick_pause="1"), before=FIXED)
    result = await restore.apply(mac.manager, {"quick_pause": "1", **HEADROOM})
    unlanded = {"volume_fixed": {"want": "2", "got": "0"}, "fixed_volume_enabled": {"want": "0", "got": "1"}}
    assert (_diff(result), mac.daemon.paths()) == (unlanded, ["/config"])


@pytest.mark.parametrize(
    ("staged", "posts"),
    [(HEADROOM, []), ({**HEADROOM, "fixed_volume": "-4"}, []), ({"fixed_volume_enabled": "0"}, ["/config"])],
    ids=["the two alone", "a level staged too", "switched off alone"],
)
async def test_mac_form_absent_headroom_level_and_the_fixed_volume_it_replaces_send_no_post(
    start_mac: StartMac, staged: dict[str, str], posts: list[str]
) -> None:
    off = FIXED_PINNED.replace(b'<fixed volume="-9"/>', b'<!--<fixed volume="-9"/>-->')
    mac = await start_mac(off, before=FIXED)
    await restore.apply(mac.manager, staged)
    assert mac.daemon.paths() == posts
