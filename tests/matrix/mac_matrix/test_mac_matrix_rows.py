"""The pipeline table is judged by the rows the ``/matrix`` page has, which the ``pipelines`` setting decides."""

import pytest
from fake_mac_http import BEFORE_XML, MATRIX_PAGE, Left
from mac_matrix_files import Row, matrix_page, row, rows_of, staged, with_matrix
from mac_rig import MatrixSide, StartMac, saved

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged

LOWPASS = "iir:type=lp;f=90;q=0.7"
#: A two-row table with a filter in each row, and the same with the second row's filter gone.
FILTERED = with_matrix(*rows_of("/x/home/a.wav", "/x/home/b.wav"))
HALF_FILTERED = with_matrix(*rows_of("/x/home/a.wav", ""))
#: A post-process chain correcting for a DAC the captured page does not list.
CORRECTED = '<plugin dac0="Holo" enabled="1" type="correction"/>'
CROSSFED = '<plugin enabled="1" type="bauer"/>'


@pytest.mark.parametrize(
    ("wanted", "written", "outcome"),
    [
        (row(0, 0, "0"), row(0, 0, "0.00"), RestoreOutcome.APPLIED),
        (row(0, 0, "-3"), row(0, 0, "-3.5"), RestoreOutcome.UNCONVERGED),
        (row(0, 0, "-1"), row(0, 0, "-1", gainunit="Lin"), RestoreOutcome.UNCONVERGED),
        (row(0, 0, process=f"{LOWPASS},/x/home/a.wav"), row(0, 0, process=f"{LOWPASS},a.wav"), RestoreOutcome.APPLIED),
        (row(0, 0, process="/x/home/a.wav"), row(0, 0, process="/y/a.wav"), RestoreOutcome.UNCONVERGED),
        (row(0, 0, process=f"{LOWPASS},a.wav"), row(0, 0, process=f"a.wav,{LOWPASS}"), RestoreOutcome.UNCONVERGED),
        (row(1, 0), row(0, 0), RestoreOutcome.UNCONVERGED),
    ],
    ids=[
        "gain spelled otherwise",
        "another gain",
        "another gain unit",
        "a filter by its bare name",
        "a filter of that name elsewhere",
        "the stages in another order",
        "another source",
    ],
)
async def test_mac_matrix_rows_are_compared_by_what_they_do(
    start_mac: StartMac, wanted: Row, written: Row, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(written, row(1, 1)))]))
    assert (await restore.apply(mac.manager, staged(wanted, row(1, 1)))).outcome is outcome


async def test_mac_matrix_rows_that_landed_are_posted_once(start_mac: StartMac) -> None:
    mac = await start_mac(matrix=MatrixSide(leaves=[Left(with_matrix(row(0, 0, "0.00"), row(1, 1, "-3.0")))]))
    await restore.apply(mac.manager, staged(row(0, 0), row(1, 1, "-3")))
    assert mac.daemon.paths() == ["/matrix"]


async def test_mac_matrix_rows_taken_out_are_posted_as_the_daemons_unset_row(start_mac: StartMac) -> None:
    before = with_matrix(row(0, 0), row(0, 1, "-6", LOWPASS))
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(with_matrix(row(0, 0), row(1, 1)))]))
    result = await restore.apply(mac.manager, staged(row(0, 0)))
    sent = mac.daemon.posts[0].fields
    second = {name: sent[f"{name}_1"] for name in ("source", "gain", "gainunit", "mixdown", "process")}
    assert (result.outcome, second) == (RestoreOutcome.APPLIED, row(1, 1))


@pytest.mark.parametrize(
    ("written", "outcome"),
    [
        (with_matrix(row(0, 0)), RestoreOutcome.APPLIED),
        (with_matrix(row(0, 0), row(0, 1, "-6", LOWPASS)), RestoreOutcome.UNCONVERGED),
        (with_matrix(row(0, 0), row(1, 1), row(5, 0)), RestoreOutcome.APPLIED),
    ],
    ids=["gone from the file", "still in the file", "one the page has no row for"],
)
async def test_mac_matrix_rows_past_the_staged_ones_must_do_nothing_where_the_page_has_them(
    start_mac: StartMac, written: bytes, outcome: RestoreOutcome
) -> None:
    before = with_matrix(row(0, 0), row(0, 1, "-6", LOWPASS))
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(written)]))
    assert (await restore.apply(mac.manager, staged(row(0, 0)))).outcome is outcome


#: Thirty-two rows as the file holds them, and the same as the browser stages them with the first one's gain moved.
LONG = [row(i, i, "0.00") for i in range(31)] + [row(3, 0, "-2")]


@pytest.mark.parametrize(
    ("before", "table"),
    [
        (with_matrix(*LONG), [row(0, 0, "-4"), *(row(i, i) for i in range(1, 31)), row(3, 0, "-2")]),
        (with_matrix(*rows_of("", "")), [row(0, 0, "-4"), row(1, 1), row(2, 2)]),
    ],
    ids=["as the file has them", "unset, and not in the file"],
)
async def test_mac_matrix_rows_past_the_page_do_not_stop_a_table_that_leaves_them_as_they_are(
    start_mac: StartMac, before: bytes, table: list[Row]
) -> None:
    left = with_matrix(row(0, 0, "-4"), row(1, 1))
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(left)]))
    result = await restore.apply(mac.manager, staged(*table))
    assert (result.outcome, mac.daemon.posts[0].fields["gain_0"]) == (RestoreOutcome.APPLIED, "-4")


THIRD_ROW = staged(row(0, 0, "-4"), row(1, 1), row(0, 1))


async def test_mac_matrix_rows_past_the_page_are_reported_and_the_other_fields_posted_once(start_mac: StartMac) -> None:
    before = with_matrix(row(0, 0, "-2"), row(1, 1))
    left = with_matrix(row(0, 0, "-2"), row(1, 1), plugins=CROSSFED)
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(left)]))
    result = await restore.apply(mac.manager, {**THIRD_ROW, "post_bauer_enabled": "1"})
    assert isinstance(result, RestoreUnconverged)
    assert (list(result.diff), [post.fields["gain_0"] for post in mac.daemon.posts]) == (["matrix_pipelines"], ["-2"])


async def test_mac_matrix_rows_are_all_sent_once_the_pipelines_setting_makes_room(start_mac: StartMac) -> None:
    wider = saved(BEFORE_XML, auto_family="1", pipelines="3")
    left = with_matrix(row(0, 0, "-4"), row(1, 1), row(0, 1), xml=wider)
    after = matrix_page(*rows_of("", "", ""))
    mac = await start_mac(wider, matrix=MatrixSide(page_after_config=after, leaves=[Left(left)]))
    result = await restore.apply(mac.manager, {**THIRD_ROW, "pipelines": "3"})
    sent = mac.daemon.posts[-1].fields
    assert (result.outcome, sent["source_2"], sent["mixdown_2"]) == (RestoreOutcome.APPLIED, "0", "1")


@pytest.mark.parametrize(
    ("before", "written", "field"),
    [
        (FILTERED, HALF_FILTERED, "matrix_pipelines"),
        (
            with_matrix(*rows_of("", ""), plugins=CORRECTED),
            with_matrix(*rows_of("", ""), plugins=CORRECTED.replace("Holo", "")),
            "post_correction_dac0",
        ),
    ],
    ids=["a filter", "the DAC corrected for"],
)
async def test_mac_matrix_rows_and_dac_nobody_staged_are_reported_when_the_daemon_drops_them(
    start_mac: StartMac, before: bytes, written: bytes, field: str
) -> None:
    mac = await start_mac(before=before, matrix=MatrixSide(leaves=[Left(saved(written, engine="0"))]))
    result = await restore.apply(mac.manager, {"matrix_engine": "0"})
    assert isinstance(result, RestoreUnconverged)
    assert list(result.diff) == [field]


@pytest.mark.parametrize(
    ("page", "posts"),
    [
        (MATRIX_PAGE, 1),
        (MATRIX_PAGE.replace("selected>[none]</option>", 'selected>[none]</option><option value="Holo">H</option>'), 3),
    ],
    ids=["not listed", "listed"],
)
async def test_mac_matrix_rows_posts_a_dac_again_only_when_the_page_lists_it(
    start_mac: StartMac, page: str, posts: int
) -> None:
    before = with_matrix(*rows_of("", ""), plugins=CORRECTED)
    dropped = with_matrix(*rows_of("", ""), plugins=CORRECTED.replace("Holo", ""), engine="0")
    mac = await start_mac(before=before, matrix=MatrixSide(page=page, leaves=[Left(dropped)]))
    await restore.apply(mac.manager, {"matrix_engine": "0"})
    assert len(mac.daemon.posts) == posts


async def test_mac_matrix_rows_post_the_same_table_again_after_the_daemon_dropped_a_filter(start_mac: StartMac) -> None:
    left = [Left(saved(HALF_FILTERED, engine="0")), Left(saved(FILTERED, engine="0"))]
    mac = await start_mac(before=FILTERED, matrix=MatrixSide(leaves=left))
    await restore.apply(mac.manager, {"matrix_engine": "0"})
    assert [post.fields["process_1"] for post in mac.daemon.posts] == ["/x/home/b.wav", "/x/home/b.wav"]
