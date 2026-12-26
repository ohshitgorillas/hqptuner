"""A staged apply on a Mac daemon posts its whole ``/config`` form, filled from the local ``hqplayerd.xml``."""

import contextlib
from pathlib import Path
from typing import Any

import pytest
from conftest import DaemonFactory, StartManager
from fake_mac_http import BEFORE_XML

from hqptuner.conf.presetzip import NoWorkingConfigError
from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome
from mac_config.conftest import StartMac, saved

#: What ``hqplayerd-mac-6.3.2-before.xml`` says in the page's fields, with ``quick_pause`` staged on. ``auto_family``
#: is on because every config write pins it. The boxes that are off are not here: a browser leaves them out.
QUICK_PAUSE_BODY = {
    "title": "HQPlayerEmbedded",
    "backend": "coreaudio",
    "mode": "sdm",
    "volume_fixed": "1",
    "fixed_volume": "-3",
    "volume_max": "-3",
    "volume_min": "-60",
    "defaults_volume": "-3",
    "gain_comp": "0",
    "channels": "2",
    "fft_size": "512",
    "idle_time": "60000",
    "pipelines": "2",
    "auto_family": "1",
    "quick_pause": "1",
    "short_buffer": "0",
    "multicore": "auto",
    "ecores": "default",
    "nblocks": "0",
    "log_enabled": "1",
    "log_file": "/tmp/hqplayerd.log",
    "dsd_6db": "1",
    "noise_filter": "12",
    "pcm_conversion": "12",
    "filter1x": "67",
    "filter": "67",
    "dither": "5",
    "samplerate": "0",
    "defaults_samplerate": "384000",
    "oversampling1x": "77",
    "oversampling": "77",
    "integrator": "5",
    "sdm_conversion": "2",
    "modulator": "35",
    "bitrate": "0",
    "defaults_bitrate": "22579200",
    "coreaudio_device": "114",
    "coreaudio_offset": "0",
    "coreaudio_bits": "32",
    "net_device": "default/hw:0,0",
    "net_bits": "0",
    "net_period": "0",
}
QUICK_PAUSED = saved(BEFORE_XML, auto_family="1", quick_pause="1")


async def test_mac_config_form_is_posted_once_and_no_restore(start_mac: StartMac) -> None:
    mac = await start_mac(QUICK_PAUSED)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.paths() == ["/config"]


async def test_mac_config_form_carries_every_field_from_the_local_file(start_mac: StartMac) -> None:
    mac = await start_mac(QUICK_PAUSED)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.bodies() == [QUICK_PAUSE_BODY]


async def test_mac_config_form_takes_a_value_from_the_file_over_the_one_the_page_renders(start_mac: StartMac) -> None:
    before = saved(BEFORE_XML, fft_size="4096")
    mac = await start_mac(saved(before, auto_family="1", quick_pause="1"), before=before)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.bodies()[0]["fft_size"] == "4096"


@pytest.mark.parametrize(
    ("before", "posted"),
    [(saved(BEFORE_XML, device="7"), "7"), (BEFORE_XML.replace(b' device="114"', b""), "")],
    ids=["configured, not listed", "none configured"],
)
async def test_mac_config_form_posts_the_files_device_and_never_the_first_listed(
    start_mac: StartMac, before: bytes, posted: str
) -> None:
    mac = await start_mac(saved(before, auto_family="1", quick_pause="1"), before=before)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.bodies()[0]["coreaudio_device"] == posted


async def test_mac_config_form_leaves_out_a_box_staged_off(start_mac: StartMac) -> None:
    mac = await start_mac(saved(BEFORE_XML, auto_family="1", dsd_6db="0"))
    await restore.apply(mac.manager, {"dsd_6db": "0"})
    assert "dsd_6db" not in mac.daemon.bodies()[0]


async def test_mac_config_form_turns_fixed_volume_on_when_only_its_level_is_staged(start_mac: StartMac) -> None:
    fixed = BEFORE_XML.replace(b'<!--<fixed volume="-3"/>-->', b'<fixed volume="-6"/>')
    mac = await start_mac(saved(fixed, auto_family="1"))
    await restore.apply(mac.manager, {"fixed_volume": "-6"})
    body = mac.daemon.bodies()[0]
    assert (body.get("fixed_volume_enabled"), body["fixed_volume"]) == ("1", "-6")


@pytest.mark.parametrize(
    ("field", "value", "written"),
    [
        ("multicore", "1", saved(BEFORE_XML, auto_family="1", multicore="1")),
        ("coreaudio_bits", "24", saved(BEFORE_XML, auto_family="1", dac_bits="24")),
    ],
    ids=["engine attribute", "coreaudio attribute"],
)
async def test_mac_config_form_posts_a_staged_field_only_the_mac_page_has(
    start_mac: StartMac, field: str, value: str, written: bytes
) -> None:
    mac = await start_mac(written)
    await restore.apply(mac.manager, {field: value})
    assert mac.daemon.bodies()[0][field] == value


@pytest.mark.parametrize(
    ("written", "outcome"),
    [
        (saved(BEFORE_XML, auto_family="1", multicore="1"), RestoreOutcome.APPLIED),
        (saved(BEFORE_XML, auto_family="1"), RestoreOutcome.UNCONVERGED),
    ],
    ids=["written", "not written"],
)
async def test_mac_config_form_applies_only_when_the_local_file_holds_the_staged_value(
    start_mac: StartMac, written: bytes, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(written)
    assert (await restore.apply(mac.manager, {"multicore": "1"})).outcome is outcome


@pytest.mark.parametrize(
    ("before", "posts"), [(None, []), (b"", []), (BEFORE_XML, ["/config"])], ids=["missing", "empty", "there"]
)
async def test_mac_config_form_is_posted_only_when_there_is_a_local_config_file(
    start_mac: StartMac, before: bytes | None, posts: list[str]
) -> None:
    mac = await start_mac(QUICK_PAUSED, before=before)
    with contextlib.suppress(NoWorkingConfigError):
        await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.paths() == posts


@pytest.mark.parametrize("before", [None, b""], ids=["missing", "empty"])
async def test_mac_config_form_apply_fails_without_a_local_config_file(
    start_mac: StartMac, before: bytes | None
) -> None:
    mac = await start_mac(before=before)
    with pytest.raises(NoWorkingConfigError):
        await restore.apply(mac.manager, {"quick_pause": "1"})


async def test_mac_config_form_is_not_used_on_a_linux_daemon(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, tmp_path: Path
) -> None:
    port, _, _ = await daemon(_platform="Linux")
    manager = await start_manager(http_daemon["_port"], hqp_control_port=port, hqp_config_dir=tmp_path)
    await restore.apply(manager, {"title": "Renamed"})
    assert http_daemon["_restore_attempts"] == 1
