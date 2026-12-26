"""A staged matrix change on a Mac daemon posts its whole multipart ``/matrix`` form, and no ``/restore``."""

import json
from typing import Any

import pytest
from conftest import DaemonFactory, StartManager
from fake_mac_http import BEFORE_XML, Left
from mac_matrix_files import matrix_page, row, rows_of, staged, ticked, with_matrix
from mac_rig import MatrixSide, StartMac, saved

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged, RestoreWriteFailedError

CROSSFEED = {"post_bauer_enabled": "1"}
#: What the captured page renders, with the crossfeed box on. The boxes that are off are not here: a browser leaves
#: them out.
CROSSFEED_BODY = {
    "engine": "1",
    "iir2fir": "0",
    "ringlimit": "-1",
    "profile": "",
    "source_0": "0",
    "gain_0": "0",
    "gainunit_0": "dB",
    "mixdown_0": "0",
    "process_0": "",
    "source_1": "1",
    "gain_1": "0",
    "gainunit_1": "dB",
    "mixdown_1": "1",
    "process_1": "",
    "post_correction_dac0": "",
    "post_bauer_enabled": "1",
    "post_bauer_preset": "default",
    "post_bauer_frequency": "700",
    "post_bauer_level": "4.5",
    "post_loudness_lowfreq": "80",
    "post_loudness_lowsteep": "0.5",
    "post_loudness_lowlevel": "20",
    "post_loudness_lowtype": "lshelf",
    "post_loudness_highfreq": "5000",
    "post_loudness_highsteep": "1.0",
    "post_loudness_highlevel": "10",
    "post_loudness_hightype": "hshelf",
    "post_loudness_rangelow": "-60",
    "post_loudness_rangehigh": "-20",
}
BAUER = '<plugin enabled="1" type="bauer"/>'
CROSSFED = with_matrix(*rows_of("", ""), plugins=BAUER)
#: The config file with ``quick_pause`` on, as a ``/config`` post leaves it.
PAUSED = saved(BEFORE_XML, auto_family="1", quick_pause="1")


async def test_mac_matrix_form_is_posted_once_and_nothing_else(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED)]))
    await restore.apply(mac.manager, CROSSFEED)
    assert [(post.path, post.multipart) for post in mac.daemon.posts] == [("/matrix", True)]


async def test_mac_matrix_form_carries_every_field_the_page_renders(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED)]))
    await restore.apply(mac.manager, CROSSFEED)
    assert mac.daemon.posts[0].fields == CROSSFEED_BODY


async def test_mac_matrix_form_sends_each_file_input_as_an_empty_file(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED)]))
    await restore.apply(mac.manager, CROSSFEED)
    assert mac.daemon.posts[0].files == {name: [("", b"")] for name in ("import", "filter_0", "filter_1")}


async def test_mac_matrix_form_takes_a_value_from_the_file_over_the_one_the_page_renders(start_mac: StartMac) -> None:
    before = with_matrix(row(1, 0, "-3"), row(0, 1), engine="0", enabled="1")
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(before)]))
    await restore.apply(mac.manager, CROSSFEED)
    sent = mac.daemon.posts[0].fields
    assert {name: sent.get(name) for name in ("enabled", "engine", "source_0", "gain_0", "source_1")} == {
        "enabled": "1",
        "engine": "0",
        "source_0": "1",
        "gain_0": "-3",
        "source_1": "0",
    }


async def test_mac_matrix_form_leaves_out_a_box_staged_off(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(page=ticked("post_loudness_enabled", ticked("enabled"))))
    await restore.apply(mac.manager, {"matrix_enabled": "0"})
    sent = mac.daemon.posts[0].fields
    assert (sent.get("enabled"), sent.get("post_loudness_enabled")) == (None, "1")


async def test_mac_matrix_form_never_sends_the_first_option_of_a_list_with_none_selected(start_mac: StartMac) -> None:
    page = matrix_page().replace('<option value="1" selected>overlap-add', '<option value="1">overlap-add')
    mac = await start_mac(matrix=MatrixSide(page=page, leaves=[Left(CROSSFED)]))
    await restore.apply(mac.manager, CROSSFEED)
    sent = mac.daemon.posts[0].fields
    assert (sent["engine"], sent["iir2fir"]) == ("", "0")


async def test_mac_matrix_form_goes_after_the_config_form(start_mac: StartMac) -> None:
    both = with_matrix(*rows_of("", ""), xml=PAUSED, plugins=BAUER)
    mac = await start_mac(PAUSED, matrix=MatrixSide(leaves=[Left(both)]))
    result = await restore.apply(mac.manager, {"quick_pause": "1", **CROSSFEED})
    assert (result.outcome, mac.daemon.paths()) == (RestoreOutcome.APPLIED, ["/config", "/matrix"])


async def test_mac_matrix_form_is_preceded_by_the_config_form_for_a_filter_changed_live(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED)], control={"filter1x": "45"}, keeps_live=True))
    await restore.apply(mac.manager, CROSSFEED)
    paths = mac.daemon.paths()
    assert (paths[0], paths[-1], mac.daemon.bodies()[0]["filter1x"]) == ("/config", "/matrix", "10")


@pytest.mark.parametrize(
    "unsayable", [{"alsa_bits": "24"}, {"volume_fixed": "2"}], ids=["no control for it", "a level its box cannot say"]
)
async def test_mac_matrix_form_is_preceded_by_a_filter_changed_live_beside_a_field_no_form_can_say(
    start_mac: StartMac, unsayable: dict[str, str]
) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(CROSSFED)], control={"filter1x": "45"}, keeps_live=True))
    result = await restore.apply(mac.manager, {**unsayable, **CROSSFEED})
    assert isinstance(result, RestoreUnconverged)
    sent = [post.fields.get("filter1x") for post in mac.daemon.posts]
    assert (mac.daemon.paths()[0], sent[0], unsayable.keys() - result.diff.keys()) == ("/config", "10", set())


@pytest.mark.parametrize(
    ("config", "matrix", "diff"),
    [
        (PAUSED, with_matrix(*rows_of("", ""), xml=PAUSED), {"post_bauer_enabled": {"want": "1", "got": None}}),
        (BEFORE_XML, CROSSFED, {"quick_pause": {"want": "1", "got": "0"}, "auto_family": {"want": "1", "got": "0"}}),
    ],
    ids=["the matrix half", "the config half"],
)
async def test_mac_matrix_form_apply_names_the_half_the_daemon_did_not_write(
    start_mac: StartMac, config: bytes, matrix: bytes, diff: dict[str, dict[str, str | None]]
) -> None:
    mac = await start_mac(config, matrix=MatrixSide(leaves=[Left(matrix)]))
    result = await restore.apply(mac.manager, {"quick_pause": "1", **CROSSFEED})
    assert isinstance(result, RestoreUnconverged)
    assert result.diff == diff


async def test_mac_matrix_form_never_reached_is_reported_beside_the_config_form_that_landed(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(PAUSED, matrix=MatrixSide(page_after_config=""))
    result = await restore.apply(mac.manager, {"quick_pause": "1", **CROSSFEED})
    assert isinstance(result, RestoreUnconverged)
    assert result.diff == {"post_bauer_enabled": {"want": "1", "got": None}}


async def test_mac_matrix_form_never_reached_at_all_fails_the_apply(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(page=""))
    with pytest.raises(RestoreWriteFailedError):
        await restore.apply(mac.manager, CROSSFEED)


@pytest.mark.parametrize(
    ("ringlimit", "outcome"),
    [("-1", RestoreOutcome.APPLIED), ("5", RestoreOutcome.UNCONVERGED)],
    ids=["no limit", "still limited"],
)
async def test_mac_matrix_form_clears_the_pre_ringing_limit_with_minus_one(
    start_mac: StartMac, ringlimit: str, outcome: RestoreOutcome
) -> None:
    left = with_matrix(*rows_of("", ""), ringlimit=ringlimit)
    before = with_matrix(*rows_of("", ""), ringlimit="5")
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(left)]))
    result = await restore.apply(mac.manager, {"matrix_ringlimit": ""})
    assert (result.outcome, mac.daemon.posts[0].fields["ringlimit"]) == (outcome, "-1")


@pytest.mark.parametrize(
    "edits",
    [staged(row(200, 0)), {"matrix_pipelines": "not json"}],
    ids=["a channel out of range", "no table at all"],
)
async def test_mac_matrix_form_refuses_a_bad_table_before_anything_is_posted(
    start_mac: StartMac, edits: dict[str, str]
) -> None:
    mac = await start_mac(PAUSED)
    with pytest.raises(ValueError, match="matrix_pipelines"):
        await restore.apply(mac.manager, {"quick_pause": "1", **edits})
    assert mac.daemon.paths() == []


async def test_mac_matrix_form_reports_a_field_the_page_has_no_control_for(start_mac: StartMac) -> None:
    page = matrix_page().replace('name="ringlimit"', 'name="other"')
    mac = await start_mac(matrix=MatrixSide(page=page))
    result = await restore.apply(mac.manager, {"matrix_ringlimit": "3"})
    assert isinstance(result, RestoreUnconverged)
    assert (list(result.diff), mac.daemon.paths()) == (["matrix_ringlimit"], [])


async def test_mac_matrix_form_is_not_used_on_a_linux_daemon(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory
) -> None:
    port, _, _ = await daemon(_platform="Linux")
    manager = await start_manager(http_daemon["_port"], hqp_control_port=port)
    await restore.apply(manager, {"post_bauer_frequency": "500", "matrix_pipelines": json.dumps(rows_of("", ""))})
    assert http_daemon["_restore_attempts"] == 1
