"""Saving a station from the Station builder.

A New station is the running config with the builder's answers written over it. A saved station is its saved file with
the answers written over it. The decision of what a save costs is a pure function of two facts and is tested alone;
what each cost does runs against the fake daemon, whose ``/backup`` serves the running config and whose counters say
what reached it.
"""

import io
import zipfile
from typing import Any

import fake_http
import httpx
import pytest
from fake_config_xml import cfg_xml

from hqptuner.conf import engineconf, presetconf
from hqptuner.conf.xmledit import GroundingError
from hqptuner.core import stationsave
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.stationsave import Cost
from hqptuner.presets.presetlane import NoRunningConfigToSaveError

SAVED = "Den"
OTHER = "Office"
NEW = "Day"
ANSWERS = {"title": "Kitchen"}
#: A saved station whose settings differ from the running config's in fields the answers never name. No station here
#: holds a matrix profile without a chain: ``presetconf.apply_edits`` gives such a profile its chain on every write.
SAVED_XML = cfg_xml(fake_http.state(title="Den", filter="5", dither="1", _profiles={}))
OTHER_XML = cfg_xml(fake_http.state(title="Office", _profiles={}))


@pytest.mark.parametrize(
    ("loaded", "hardware_changed", "cost"),
    [
        pytest.param(False, False, Cost.STORE_ONLY, id="not-loaded"),
        pytest.param(False, True, Cost.HARDWARE_RESTART, id="not-loaded-hardware"),
        pytest.param(True, False, Cost.LOAD, id="loaded"),
        pytest.param(True, True, Cost.LOAD, id="loaded-hardware"),
    ],
)
def test_what_a_save_costs_follows_whether_the_station_is_loaded_and_the_hardware_changed(
    *, loaded: bool, hardware_changed: bool, cost: Cost
) -> None:
    assert stationsave.cost_of(loaded=loaded, hardware_changed=hardware_changed) is cost


@pytest.fixture
def mgr(http_manager: ConnectionManager, http_daemon: dict[str, Any]) -> ConnectionManager:
    """A manager holding two saved stations, the second of them loaded, on a daemon running no chain-less profile."""
    http_daemon["_profiles"] = {}
    store = http_manager.presetops.store
    store.save(SAVED, SAVED_XML)
    store.save(OTHER, OTHER_XML)
    store.set_active(OTHER)
    return http_manager


async def running_config(mgr: ConnectionManager) -> dict[str, str]:
    """The config the fake daemon is running, in form-field terms."""
    return presetconf.read_config(engineconf.base_config_xml(await mgr.require_http().backup()))


def stored(mgr: ConnectionManager, name: str) -> dict[str, str]:
    return presetconf.read_config(mgr.presetops.store.read(name))


async def test_a_new_station_holds_the_running_config_with_the_answers_written_over_it(mgr: ConnectionManager) -> None:
    running = await running_config(mgr)
    await stationsave.save_station(mgr, NEW, source=None, answers=ANSWERS)
    assert stored(mgr, NEW) == {**running, **ANSWERS}


async def test_a_new_station_with_nothing_running_is_refused(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    bare = io.BytesIO()
    with zipfile.ZipFile(bare, "w") as z:
        z.writestr("data/library.xml", b"<library/>")
    http_daemon["_backups"].append(bare.getvalue())
    with pytest.raises(NoRunningConfigToSaveError):
        await stationsave.save_station(mgr, NEW, source=None, answers=ANSWERS)


async def test_a_saved_station_changes_only_where_the_answers_differ(mgr: ConnectionManager) -> None:
    before = stored(mgr, SAVED)
    await stationsave.save_station(mgr, SAVED, source=SAVED, answers=ANSWERS)
    after = stored(mgr, SAVED)
    assert ({k for k in after if after[k] != before.get(k)}, after["title"]) == ({"title"}, "Kitchen")


async def test_saving_a_station_that_is_not_loaded_sends_the_daemon_nothing(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    await stationsave.save_station(mgr, SAVED, source=SAVED, answers=ANSWERS)
    assert (stored(mgr, SAVED)["title"], http_daemon["_restore_attempts"], http_daemon["_backup_reads"]) == (
        "Kitchen",
        0,
        0,
    )


async def test_saving_a_new_station_reads_the_daemon_and_restores_nothing(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    await stationsave.save_station(mgr, NEW, source=None, answers=ANSWERS)
    assert (http_daemon["_restore_attempts"], http_daemon["_backup_reads"]) == (0, 1)


@pytest.mark.parametrize(("source", "name"), [(None, NEW), (SAVED, SAVED)], ids=["new", "saved"])
async def test_a_save_that_is_not_of_the_loaded_station_leaves_the_active_pointer_where_it_was(
    mgr: ConnectionManager, source: str | None, name: str
) -> None:
    await stationsave.save_station(mgr, name, source=source, answers=ANSWERS)
    assert mgr.presetops.store.active == OTHER


async def test_saving_under_a_changed_name_leaves_the_station_under_the_new_name_only(mgr: ConnectionManager) -> None:
    mgr.presetops.matrix_modes.write(SAVED, "headphones")
    saved = await stationsave.save_station(mgr, NEW, source=SAVED, answers=ANSWERS)
    assert (saved.name, mgr.presetops.store.names(), mgr.presetops.matrix_modes.read()) == (
        NEW,
        [NEW, OTHER],
        {NEW: "headphones"},
    )


async def test_a_renamed_station_holds_its_saved_file_with_the_answers_written_over_it(mgr: ConnectionManager) -> None:
    before = stored(mgr, SAVED)
    await stationsave.save_station(mgr, NEW, source=SAVED, answers=ANSWERS)
    assert stored(mgr, NEW) == {**before, **ANSWERS}


@pytest.mark.parametrize("source", [None, SAVED])
async def test_an_answer_that_is_not_a_config_field_is_refused_and_nothing_is_stored_or_renamed(
    mgr: ConnectionManager, source: str | None
) -> None:
    with pytest.raises(GroundingError):
        await stationsave.save_station(mgr, NEW, source=source, answers={"no_such_field": "1"})
    assert mgr.presetops.store.names() == [SAVED, OTHER]


async def test_saving_the_loaded_station_restores_the_daemon_once_onto_the_saved_station(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    saved = await stationsave.save_station(mgr, OTHER, source=OTHER, answers=ANSWERS)
    assert (saved.restarted, http_daemon["_restore_attempts"], (await running_config(mgr))["title"]) == (
        True,
        1,
        "Kitchen",
    )


async def test_saving_the_loaded_station_under_a_changed_name_runs_the_renamed_station(mgr: ConnectionManager) -> None:
    await stationsave.save_station(mgr, NEW, source=OTHER, answers=ANSWERS)
    assert (mgr.presetops.store.names(), mgr.presetops.store.active, (await running_config(mgr))["title"]) == (
        [NEW, SAVED],
        NEW,
        "Kitchen",
    )


COREAUDIO = {"backend": "coreaudio", "coreaudio_device": "Built-in Output"}


async def test_a_station_saved_with_the_coreaudio_backend_and_a_device_loads_with_both(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    await stationsave.save_station(mgr, OTHER, source=OTHER, answers=COREAUDIO)
    with zipfile.ZipFile(io.BytesIO(http_daemon["_restore_bytes"])) as loaded:
        config = presetconf.read_config(loaded.read("hqplayerd.xml"))
    assert {name: config.get(name) for name in COREAUDIO} == COREAUDIO


async def test_a_daemon_that_refuses_the_load_leaves_the_saved_file_written(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    http_daemon["_restore_refusals"] = 1
    with pytest.raises(httpx.HTTPError):
        await stationsave.save_station(mgr, OTHER, source=OTHER, answers=ANSWERS)
    assert (stored(mgr, OTHER)["title"], http_daemon["_restore_attempts"]) == ("Kitchen", 1)


HARDWARE = {"cuda": "convolution"}


def engine_of(mgr: ConnectionManager, name: str) -> dict[str, str]:
    return engineconf.read_engine_attrs(mgr.presetops.store.read(name))


async def test_hardware_answers_saved_with_the_loaded_station_reach_every_station_and_restart_the_engine_once(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    saved = await stationsave.save_station(mgr, OTHER, source=OTHER, answers=ANSWERS, hardware=HARDWARE)
    held = [engine_of(mgr, name)["cuda"] for name in mgr.presetops.store.names()]
    assert (saved.restarted, http_daemon["_restore_attempts"], held) == (True, 1, ["convolution", "convolution"])


async def test_hardware_answers_saved_with_a_station_that_is_not_loaded_restart_the_engine_once(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    saved = await stationsave.save_station(mgr, SAVED, source=SAVED, answers=ANSWERS, hardware=HARDWARE)
    held = [engine_of(mgr, name)["cuda"] for name in mgr.presetops.store.names()]
    assert (saved.restarted, http_daemon["_restore_attempts"], held) == (True, 1, ["convolution", "convolution"])


async def test_hardware_answers_the_running_config_holds_restart_nothing_and_still_reach_stations_that_differ(
    mgr: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    mgr.presetops.store.save(OTHER, cfg_xml(fake_http.state(title="Office", cuda="0", _profiles={})))
    saved = await stationsave.save_station(mgr, SAVED, source=SAVED, answers=ANSWERS, hardware={"cuda": "1"})
    assert (saved.restarted, http_daemon["_restore_attempts"], engine_of(mgr, OTHER)["cuda"]) == (False, 0, "1")


async def test_a_new_station_saved_with_hardware_holds_the_answers(mgr: ConnectionManager) -> None:
    await stationsave.save_station(mgr, NEW, source=None, answers=ANSWERS, hardware=HARDWARE)
    assert engine_of(mgr, NEW)["cuda"] == "convolution"


@pytest.mark.parametrize("hardware", [{"cuda": "7"}, {"nonsense": "1"}], ids=["outside-domain", "not-an-attribute"])
async def test_an_override_the_engine_does_not_take_is_refused_before_anything_is_written(
    mgr: ConnectionManager, hardware: dict[str, str]
) -> None:
    before = mgr.presetops.store.read(SAVED)
    with pytest.raises(ValueError, match=r"cuda|nonsense"):
        await stationsave.save_station(mgr, NEW, source=SAVED, answers=ANSWERS, hardware=hardware)
    assert (mgr.presetops.store.read(SAVED), mgr.presetops.store.names()) == (before, [SAVED, OTHER])
