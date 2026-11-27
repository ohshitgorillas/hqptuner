"""The ``switch_to`` apply path, the ``apply_engine`` error returns, and
``persist_backup``'s write-or-abort backup persistence — all driven
against the faithful fake daemon."""

import contextlib
from collections.abc import Coroutine
from pathlib import Path
from typing import Any

import httpx
import pytest
from conftest import ManagerFactory
from restart_wire import through_restarts
from virtual_clock import VirtualClock

from hqptuner.conf.httpauth import HttpLaneDeclinedError
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane
from hqptuner.presets.presetops import BackupFailedError

# --- apply with switch_to: load the previewed preset, then the edits ----------

#: A window the daemon's restart comes back inside: each restart is out of reach for five clock seconds.
RESTART_WINDOW = 15.0


def _applying(manager: ConnectionManager, edits: dict[str, str]) -> Coroutine[Any, Any, None]:
    """An apply of ``edits`` that switches to the saved preset ``Base``."""

    async def apply() -> None:
        await manager.applyops.apply({}, edits, switch_to="Base")

    return apply()


async def test_apply_with_switch_to_reports_the_loaded_preset(http_manager: ConnectionManager) -> None:
    await presetlane.save(http_manager, "Base")
    report = await http_manager.applyops.apply({}, {}, switch_to="Base")
    assert report.switched == presetlane.PresetActivation(name="Base")


async def test_apply_with_switch_to_restores_the_presets_config(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], clock: VirtualClock
) -> None:
    manager = http_manager_factory(http_daemon, alarm_threshold=RESTART_WINDOW)
    await presetlane.save(manager, "Base")
    http_daemon["title"] = "Drift"
    await through_restarts(manager, clock, _applying(manager, {}), restarts=1)
    assert http_daemon["title"] == "Opal"


async def test_apply_with_switch_to_lands_staged_edits_on_top_of_the_preset(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any], clock: VirtualClock
) -> None:
    manager = http_manager_factory(http_daemon, alarm_threshold=RESTART_WINDOW)
    await presetlane.save(manager, "Base")
    await through_restarts(manager, clock, _applying(manager, {"title": "Tweaked"}), restarts=2)
    assert http_daemon["title"] == "Tweaked"


# --- the [default] preset read serves the running config ----------------------


async def test_reading_the_default_preset_serves_the_running_config(http_manager: ConnectionManager) -> None:
    assert (await presetlane.read(http_manager, ""))["title"] == "Opal"


# --- apply_engine error returns ------------------------------------------------


async def test_apply_engine_without_credentials_declines_the_http_lane() -> None:
    manager = ConnectionManager(Config(), clock=VirtualClock())
    with pytest.raises(HttpLaneDeclinedError):
        await manager.applyops.apply_engine({"cuda": "0"})


async def test_apply_engine_reports_an_unreachable_http_lane(dead_lane_manager: ConnectionManager) -> None:
    with pytest.raises(httpx.HTTPError):
        await dead_lane_manager.applyops.apply_engine({"cuda": "0"})


async def test_a_save_that_cannot_reach_the_daemon_reports_its_failure(dead_lane_manager: ConnectionManager) -> None:
    with pytest.raises(httpx.HTTPError):
        await presetlane.save(dead_lane_manager, "Studio")


# --- persist_backup: the backup is taken before a destructive restore, so a --
# --- failed write must abort rather than let the restore proceed uncovered --


def test_persist_backup_raises_when_the_directory_is_unwritable(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the backup dir should be")
    manager = ConnectionManager(
        Config(backup_dir=blocker / "backups", preset_dir=tmp_path / "presets"), clock=VirtualClock()
    )
    with pytest.raises(BackupFailedError):
        manager.presetops.persist_backup_for_apply(b"archive-bytes")


async def test_a_failed_backup_aborts_a_load_before_any_restore(
    tmp_path: Path, http_daemon: dict[str, Any], http_manager_factory: ManagerFactory
) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file where the backup dir should be")
    manager = http_manager_factory(http_daemon, backup_dir=blocker / "backups", preset_dir=tmp_path / "presets")
    await presetlane.save(manager, "Base")  # its own daemon mirror already posts one /restore
    before = http_daemon.get("_restore_attempts", 0)
    with contextlib.suppress(BackupFailedError):
        await presetlane.load(manager, "Base")
    assert http_daemon.get("_restore_attempts", 0) == before
