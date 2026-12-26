"""A Mac daemon writes the config file itself, so what it saved is judged by what the form's controls can say."""

import pytest
from fake_mac_http import BEFORE_XML

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnconverged
from mac_config.conftest import StartMac, saved

PINNED = saved(BEFORE_XML, auto_family="1")


async def test_mac_readback_takes_a_fixed_volume_saved_as_minus_three_for_the_checked_box(start_mac: StartMac) -> None:
    mac = await start_mac(PINNED)
    await restore.apply(mac.manager, {"volume_fixed": "1"})
    assert mac.daemon.paths() == ["/config"]


@pytest.mark.parametrize(
    ("staged", "written", "outcome"),
    [
        ({"volume_fixed": "1"}, PINNED, RestoreOutcome.APPLIED),
        ({"volume_fixed": "1"}, saved(PINNED, volume_fixed="2"), RestoreOutcome.UNCONVERGED),
        ({"volume_fixed": "0"}, PINNED.replace(b' volume_fixed="-3"', b""), RestoreOutcome.APPLIED),
        ({"volume_fixed": "0"}, PINNED, RestoreOutcome.UNCONVERGED),
        ({"gain_comp": "-0.5"}, saved(PINNED, gain_comp="-0.50"), RestoreOutcome.APPLIED),
        ({"gain_comp": "-0.5"}, saved(PINNED, gain_comp="-0.05"), RestoreOutcome.UNCONVERGED),
        ({"gain_comp": "-0.5"}, saved(PINNED, gain_comp="none"), RestoreOutcome.UNCONVERGED),
        ({"dsd_6db": "0"}, PINNED.replace(b' dsd_6db="1"', b""), RestoreOutcome.APPLIED),
        ({"nblocks": "2"}, saved(PINNED, nblocks="2.0"), RestoreOutcome.UNCONVERGED),
    ],
    ids=[
        "fixed volume at -3 dB",
        "fixed volume at -6 dB",
        "fixed volume off, attribute dropped",
        "fixed volume still on",
        "number spelled otherwise",
        "another number",
        "no number",
        "box off, attribute dropped",
        "a list value spelled otherwise",
    ],
)
async def test_mac_readback_compares_each_field_by_what_its_control_can_say(
    start_mac: StartMac, staged: dict[str, str], written: bytes, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(written)
    assert (await restore.apply(mac.manager, staged)).outcome is outcome


@pytest.mark.parametrize(
    ("staged", "written", "diff"),
    [
        ({"volume_fixed": "1"}, saved(PINNED, volume_fixed="2"), {"volume_fixed": {"want": "1", "got": "2"}}),
        ({"quick_pause": "1"}, PINNED, {"quick_pause": {"want": "1", "got": "0"}}),
    ],
    ids=["fixed volume at the other level", "a box that never changed"],
)
async def test_mac_readback_names_what_did_not_land_with_the_staged_and_the_read_value(
    start_mac: StartMac, staged: dict[str, str], written: bytes, diff: dict[str, dict[str, str]]
) -> None:
    mac = await start_mac(written)
    result = await restore.apply(mac.manager, staged)
    assert isinstance(result, RestoreUnconverged)
    assert result.diff == diff
