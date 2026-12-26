"""A whole-form post rewrites the output device too, so a Mac apply answers for the device it submitted.

``hqplayerd-mac-6.3.2-after.xml`` is what the captured save left: ``coreaudio`` device 110 in place of 114, and an
empty network address and device.
"""

import pytest
from fake_mac_http import AFTER_XML, BEFORE_XML, CONFIG_PAGE

from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome, RestoreUnavailable
from mac_config.conftest import StartMac, saved

#: The captured page once the configured device is connected again.
PAGE_LISTING_114 = CONFIG_PAGE.replace('<option value="110">', '<option value="114">DAC</option><option value="110">')
SWAPPED = saved(AFTER_XML, auto_family="1")
KEPT = saved(SWAPPED, device="114")


def on(backend: str, xml: bytes) -> bytes:
    """``xml`` with its output backend set."""
    return xml.replace(b'<output type="coreaudio"/>', f'<output type="{backend}"/>'.encode())


async def test_mac_output_device_the_daemon_replaced_is_named_with_the_configured_one(start_mac: StartMac) -> None:
    mac = await start_mac(AFTER_XML)
    result = await restore.apply(mac.manager, {"quick_pause": "1"})
    assert isinstance(result, RestoreUnavailable)
    assert result.unfixable["coreaudio_device"].want == "114"


async def test_mac_output_device_the_page_does_not_list_is_posted_once(start_mac: StartMac) -> None:
    mac = await start_mac(AFTER_XML)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert mac.daemon.paths() == ["/config"]


async def test_mac_output_device_the_page_lists_is_posted_again_after_a_pass_loses_it(start_mac: StartMac) -> None:
    mac = await start_mac(SWAPPED, KEPT, page=PAGE_LISTING_114)
    await restore.apply(mac.manager, {"quick_pause": "1"})
    assert [body["coreaudio_device"] for body in mac.daemon.bodies()] == ["114", "114"]


@pytest.mark.parametrize(
    ("backend", "written", "outcome"),
    [
        ("coreaudio", KEPT, RestoreOutcome.APPLIED),
        ("coreaudio", SWAPPED, RestoreOutcome.UNAVAILABLE),
        ("network", KEPT, RestoreOutcome.UNAVAILABLE),
        ("network", saved(BEFORE_XML, auto_family="1", quick_pause="1", device="110"), RestoreOutcome.APPLIED),
    ],
    ids=[
        "network device blanked under coreaudio",
        "coreaudio device swapped under coreaudio",
        "network device blanked under network",
        "coreaudio device swapped under network",
    ],
)
async def test_mac_output_device_is_held_only_for_the_backend_in_use(
    start_mac: StartMac, backend: str, written: bytes, outcome: RestoreOutcome
) -> None:
    mac = await start_mac(on(backend, written), before=on(backend, BEFORE_XML))
    assert (await restore.apply(mac.manager, {"quick_pause": "1"})).outcome is outcome


async def test_mac_output_device_of_both_backends_is_held_under_combo(start_mac: StartMac) -> None:
    mac = await start_mac(on("combo", SWAPPED), before=on("combo", BEFORE_XML))
    result = await restore.apply(mac.manager, {"quick_pause": "1"})
    assert isinstance(result, RestoreUnavailable)
    assert {name: gone.want for name, gone in result.unfixable.items()} == {
        "coreaudio_device": "114",
        "net_device": "default/hw:0,0",
    }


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
