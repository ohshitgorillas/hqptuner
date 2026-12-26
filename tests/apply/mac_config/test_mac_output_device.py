"""A whole-form post rewrites the output device too, so a Mac apply answers for the device it submitted.

``hqplayerd-mac-6.3.2-after.xml`` is what the captured save left: ``coreaudio`` device 110 in place of 114, and an
empty network address and device. A device the page does not list and HQPlayer put another in place of is an applied
change that names both; one it left no device in place of, or one the page lists, is not.
"""

import asyncio
import dataclasses

import pytest
from fake_mac_http import AFTER_XML, BEFORE_XML, CONFIG_PAGE

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreResult, RestoreUnavailable, RestoreUnconverged
from mac_config.conftest import StartMac, saved

#: The captured page once the configured device is connected again.
PAGE_LISTING_114 = CONFIG_PAGE.replace('<option value="110">', '<option value="114">DAC</option><option value="110">')
#: The captured page once the device it lists as 69 is gone.
PAGE_WITHOUT_69 = CONFIG_PAGE.replace('<option value="69">Microsoft Teams Audio</option>', "")
#: The captured page once a network device is found.
PAGE_LISTING_ATTIC = CONFIG_PAGE.replace(
    '<select name="net_device">', '<select name="net_device"><option value="attic/hw:2,0">Attic NAA</option>'
)
SWAPPED = saved(AFTER_XML, auto_family="1")
KEPT = saved(SWAPPED, device="114", dev_name="Shanling M8 ")
#: The network device replaced by another, the ``coreaudio`` one kept.
NET_SWAPPED = saved(KEPT, address="den").replace(b' device=""', b' device="hw:1,0"')
#: How a report names the two devices of the captured save, the trailing space of ``Shanling M8 `` gone.
SHANLING = {"field": "coreaudio_device", "wanted": "Shanling M8", "in_use": "iPhone Microphone"}


def on(backend: str, xml: bytes) -> bytes:
    """``xml`` with its output backend set."""
    return xml.replace(b'<output type="coreaudio"/>', f'<output type="{backend}"/>'.encode())


def unnamed(xml: bytes) -> bytes:
    """``xml`` with no name beside its ``coreaudio`` device."""
    return xml.replace(b' dev_name="Shanling M8 "', b"").replace(b' dev_name="iPhone Microphone"', b"")


def replaced(result: RestoreResult) -> object:
    """The devices a report says HQPlayer replaced, as they go over the wire; None from one that says nothing."""
    return dataclasses.asdict(result).get("replaced")


async def test_mac_output_device_the_page_does_not_list_is_posted_once(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert [body["coreaudio_device"] for body in mac.daemon.bodies()] == ["114"]


async def test_mac_output_device_the_page_lists_is_posted_again_after_a_pass_loses_it(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED, KEPT, page=PAGE_LISTING_114)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert [body["coreaudio_device"] for body in mac.daemon.bodies()] == ["114", "114"]


@pytest.mark.parametrize(
    ("backend", "written", "page", "outcome"),
    [
        ("coreaudio", KEPT, CONFIG_PAGE, RestoreOutcome.APPLIED),
        ("coreaudio", SWAPPED, CONFIG_PAGE, RestoreOutcome.APPLIED),
        ("coreaudio", SWAPPED, PAGE_LISTING_114, RestoreOutcome.UNCONVERGED),
        ("network", KEPT, CONFIG_PAGE, RestoreOutcome.UNAVAILABLE),
        ("network", NET_SWAPPED, CONFIG_PAGE, RestoreOutcome.APPLIED),
        (
            "network",
            saved(BEFORE_XML, auto_family="1", quick_pause="1", device="110"),
            CONFIG_PAGE,
            RestoreOutcome.APPLIED,
        ),
        ("combo", SWAPPED, CONFIG_PAGE, RestoreOutcome.UNAVAILABLE),
    ],
    ids=[
        "network device blanked under coreaudio",
        "coreaudio device replaced under coreaudio",
        "coreaudio device replaced though listed",
        "network device blanked under network",
        "network device replaced under network",
        "coreaudio device replaced under network",
        "one replaced and one blanked under combo",
    ],
)
async def test_mac_output_device_lost_fails_the_apply_only_when_listed_or_left_blank(
    start_mac: StartMac, backend: str, written: bytes, page: str, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(on(backend, written), before=on(backend, BEFORE_XML), page=page)
    assert (await restore.apply(mac.manager, {"quick_pause": "1"})).outcome is outcome


@pytest.mark.parametrize(
    ("backend", "written", "named"),
    [
        ("coreaudio", KEPT, []),
        ("coreaudio", SWAPPED, [SHANLING]),
        ("network", NET_SWAPPED, [{"field": "net_device", "wanted": "default/hw:0,0", "in_use": "den/hw:1,0"}]),
    ],
    ids=["kept", "coreaudio device replaced", "network device replaced"],
)
async def test_mac_output_device_replaced_is_named_beside_the_one_in_use(
    start_mac: StartMac, backend: str, written: bytes, named: list[dict[str, str]]
) -> None:
    mac = await start_mac(on(backend, written), before=on(backend, BEFORE_XML))
    assert replaced(await restore.apply(mac.manager, {"quick_pause": "1"})) == named


@pytest.mark.parametrize(
    ("page", "wanted"), [(PAGE_LISTING_114, "DAC"), (CONFIG_PAGE, "114")], ids=["listed before", "never listed"]
)
async def test_mac_output_device_without_a_name_goes_by_its_page_label_and_else_its_value(
    start_mac: StartMac, page: str, wanted: str
) -> None:
    mac = await start_mac(unnamed(SWAPPED), before=unnamed(BEFORE_XML), page=page, page_after=CONFIG_PAGE)
    result = await restore.apply(mac.manager, {"quick_pause": "1"})
    assert replaced(result) == [{"field": "coreaudio_device", "wanted": wanted, "in_use": "iPhone Microphone"}]


@pytest.mark.parametrize(
    ("backend", "staged", "page", "written", "named"),
    [
        (
            "coreaudio",
            {"coreaudio_device": "69"},
            CONFIG_PAGE,
            SWAPPED,
            {"field": "coreaudio_device", "wanted": "Microsoft Teams Audio", "in_use": "iPhone Microphone"},
        ),
        (
            "network",
            {"net_device": "attic/hw:2,0"},
            PAGE_LISTING_ATTIC,
            NET_SWAPPED,
            {"field": "net_device", "wanted": "Attic NAA", "in_use": "den/hw:1,0"},
        ),
    ],
    ids=["coreaudio", "network"],
)
async def test_mac_output_device_staged_and_gone_by_the_apply_is_named_as_the_wanted_one(
    start_mac: StartMac, backend: str, staged: dict[str, str], page: str, written: bytes, named: dict[str, str]
) -> None:
    mac = await start_mac(on(backend, written), before=on(backend, BEFORE_XML), page=page, page_after=PAGE_WITHOUT_69)
    assert replaced(await restore.apply(mac.manager, staged)) == [named]


async def test_mac_output_device_replaced_is_reported_before_the_readback_window_ends(start_mac: StartMac) -> None:
    # timed on the second apply: on the first, waiting for the control fake to drop and reconnect takes a window too
    mac = await start_mac(KEPT, SWAPPED)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    mac.manager.readings.state = None
    began = mac.manager.clock.monotonic()
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.manager.clock.monotonic() - began < mac.manager.alarm_threshold


async def test_mac_output_device_is_not_judged_by_a_file_the_daemon_has_yet_to_rewrite(start_mac: StartMac) -> None:
    # everything but the device already stands in the file, so only the rewrite can tell what the daemon chose
    before = saved(BEFORE_XML, auto_family="1")
    mac = await start_mac(before, before=before, page_after=PAGE_WITHOUT_69)

    async def rewrite_late() -> None:
        await mac.manager.clock.sleep(mac.manager.alarm_threshold / 2)
        mac.daemon.config_file.write_bytes(SWAPPED)

    late = asyncio.create_task(rewrite_late())
    result = await restore.apply(mac.manager, {"coreaudio_device": "69"})
    await late
    assert replaced(result) == [
        {"field": "coreaudio_device", "wanted": "Microsoft Teams Audio", "in_use": "iPhone Microphone"}
    ]


@pytest.mark.parametrize("status", [401, 503], ids=["login refused", "not serving"])
async def test_mac_output_device_is_judged_once_the_restarting_daemon_serves_its_page_again(
    start_mac: StartMac, status: int
) -> None:
    mac = await start_mac(SWAPPED)
    mac.daemon.refusals = [status, status]
    result = await restore.apply(mac.manager, {"quick_pause": "1"})
    assert (replaced(result), mac.manager.readings.credentials_ok) == ([SHANLING], True)


@pytest.mark.parametrize(
    ("staged", "written", "diff"),
    [
        ({"short_buffer": "1"}, SWAPPED, {"short_buffer": {"want": "1", "got": "0"}}),
        ({"quick_pause": "1", "matrix_enabled": "1"}, SWAPPED, {"matrix_enabled": {"want": "1", "got": None}}),
    ],
    ids=["a field that did not land", "a field the form lacks"],
)
async def test_mac_output_device_replaced_is_no_part_of_another_failure(
    start_mac: StartMac, staged: dict[str, str], written: bytes, diff: dict[str, dict[str, str | None]]
) -> None:
    mac = await start_mac(written)
    result = await restore.apply(mac.manager, staged)
    assert isinstance(result, RestoreUnconverged)
    assert result.diff == diff


async def test_mac_output_device_left_blank_is_the_only_one_a_combo_apply_calls_unavailable(
    start_mac: StartMac,
) -> None:
    mac = await start_mac(on("combo", SWAPPED), before=on("combo", BEFORE_XML))
    result = await restore.apply(mac.manager, {"quick_pause": "1"})
    assert isinstance(result, RestoreUnavailable)
    assert {name: gone.want for name, gone in result.unfixable.items()} == {"net_device": "default/hw:0,0"}


async def test_mac_output_device_staged_is_the_one_held(start_mac: StartMac) -> None:
    mac = await start_mac(saved(SWAPPED, device="83"), saved(SWAPPED, device="69"))
    result = await restore.apply(mac.manager, {"coreaudio_device": "69"})
    assert (result.outcome, [body["coreaudio_device"] for body in mac.daemon.bodies()]) == (
        RestoreOutcome.APPLIED,
        ["69", "69"],
    )


async def test_mac_output_device_never_configured_fails_no_apply(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED, before=saved(BEFORE_XML, device=""))
    assert (await restore.apply(mac.manager, {"quick_pause": "1"})).outcome is RestoreOutcome.APPLIED
