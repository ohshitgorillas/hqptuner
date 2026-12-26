"""An engine-attribute apply on a Mac daemon goes through its whole ``/config`` form, which has fields for them.

The form has none for ``cuda``, ``cuda_dev`` and ``cuda_cdev``, which the hardware card sends on every apply.
"""

import contextlib
import dataclasses

import pytest
from fake_mac_http import AFTER_XML, BEFORE_XML

from hqptuner.conf.presetzip import NoWorkingConfigError
from mac_config.conftest import StartMac, saved

#: The hardware card's six settings with ``multicore`` changed: everything else at the daemon's defaults.
CARD = {"cuda": "0", "multicore": "1", "ecores": "default", "nblocks": "0", "cuda_dev": "-1", "cuda_cdev": "-1"}
CARD_SAVED = saved(BEFORE_XML, multicore="1")


def on_network(xml: bytes) -> bytes:
    """``xml`` playing through the network backend, whose device the captured save left blank."""
    return xml.replace(b'<output type="coreaudio"/>', b'<output type="network"/>')


async def test_mac_engine_apply_posts_the_config_form_once_and_no_restore(start_mac: StartMac) -> None:
    mac = await start_mac(CARD_SAVED)
    await mac.manager.applyops.apply_engine(CARD)
    assert mac.daemon.paths() == ["/config"]


@pytest.mark.parametrize(
    ("field", "value"),
    [("multicore", "1"), ("coreaudio_device", "114"), ("title", "HQPlayerEmbedded"), ("auto_family", None)],
)
async def test_mac_engine_apply_posts_the_running_config_with_only_the_overrides_changed(
    start_mac: StartMac, field: str, value: str | None
) -> None:
    mac = await start_mac(CARD_SAVED)
    await mac.manager.applyops.apply_engine(CARD)
    assert mac.daemon.bodies()[0].get(field) == value


@pytest.mark.parametrize(("attr", "value"), [("ecores", "pool"), ("nblocks", "4"), ("lpcores", "1")])
async def test_mac_engine_apply_posts_each_attribute_the_form_has(start_mac: StartMac, attr: str, value: str) -> None:
    mac = await start_mac(saved(BEFORE_XML, **{attr: value}))
    await mac.manager.applyops.apply_engine({attr: value})
    assert mac.daemon.bodies()[0][attr] == value


@pytest.mark.parametrize(
    ("overrides", "before", "written", "applied"),
    [
        (CARD, BEFORE_XML, CARD_SAVED, True),
        (CARD, BEFORE_XML, BEFORE_XML, False),
        ({**CARD, "cuda": "1"}, BEFORE_XML, CARD_SAVED, False),
        ({**CARD, "cuda_dev": "0"}, BEFORE_XML, CARD_SAVED, False),
        (
            {**CARD, "cuda": "1"},
            BEFORE_XML.replace(b"<engine ", b'<engine cuda="1" '),
            CARD_SAVED.replace(b"<engine ", b'<engine cuda="1" '),
            True,
        ),
        (CARD, BEFORE_XML, saved(AFTER_XML, multicore="1"), True),
        (CARD, BEFORE_XML, AFTER_XML, False),
        (CARD, on_network(BEFORE_XML), on_network(saved(AFTER_XML, multicore="1")), False),
    ],
    ids=[
        "the card, saved",
        "the card, not saved",
        "cuda switched on",
        "a cuda device chosen",
        "cuda as the file has it",
        "the output device replaced",
        "the output device replaced and the card not saved",
        "the output device left blank",
    ],
)
async def test_mac_engine_apply_is_confirmed_only_by_a_file_holding_every_override_and_an_output_device(
    start_mac: StartMac, overrides: dict[str, str], before: bytes, written: bytes, *, applied: bool
) -> None:
    mac = await start_mac(written, before=before)
    assert (await mac.manager.applyops.apply_engine(overrides)).verified.applied is applied


@pytest.mark.parametrize(
    ("written", "named"),
    [
        (CARD_SAVED, []),
        (
            saved(AFTER_XML, multicore="1"),
            [{"field": "coreaudio_device", "wanted": "Shanling M8", "in_use": "iPhone Microphone"}],
        ),
    ],
    ids=["kept", "replaced"],
)
async def test_mac_engine_apply_names_the_output_device_replaced_and_the_one_in_use(
    start_mac: StartMac, written: bytes, named: list[dict[str, str]]
) -> None:
    mac = await start_mac(written)
    result = await mac.manager.applyops.apply_engine(CARD)
    assert dataclasses.asdict(result).get("replaced") == named


async def test_mac_engine_apply_reports_the_attributes_read_back(start_mac: StartMac) -> None:
    mac = await start_mac(CARD_SAVED)
    verified = (await mac.manager.applyops.apply_engine(CARD)).verified
    assert verified.engine == {"multicore": "1", "ecores": "default", "lpcores": "0", "nblocks": "0"}


async def test_mac_engine_apply_to_all_presets_reaches_the_running_config_alone(start_mac: StartMac) -> None:
    mac = await start_mac(CARD_SAVED)
    presets = mac.daemon.config_file.parent / "cfgs"
    presets.mkdir()
    (presets / "Lounge.xml").write_bytes(BEFORE_XML)
    result = await mac.manager.applyops.apply_engine(CARD, all_presets=True)
    assert result.members == ["hqplayerd.xml"]


async def test_mac_engine_apply_is_refused_without_a_local_config_file(start_mac: StartMac) -> None:
    mac = await start_mac(before=None)
    with pytest.raises(NoWorkingConfigError):
        await mac.manager.applyops.apply_engine(CARD)


@pytest.mark.parametrize(
    ("before", "overrides", "posts"),
    [(b"", CARD, []), (BEFORE_XML, {"cuda": "1"}, []), (BEFORE_XML, CARD, ["/config"])],
    ids=["empty config file", "only an attribute the form lacks", "the card"],
)
async def test_mac_engine_apply_posts_only_what_the_form_can_carry_from_a_config_it_can_read(
    start_mac: StartMac, before: bytes, overrides: dict[str, str], posts: list[str]
) -> None:
    mac = await start_mac(CARD_SAVED, before=before)
    with contextlib.suppress(NoWorkingConfigError):
        await mac.manager.applyops.apply_engine(overrides)
    assert mac.daemon.paths() == posts
