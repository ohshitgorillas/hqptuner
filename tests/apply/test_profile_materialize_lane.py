"""The persistent apply lane materializes the profile the engine is running.

The active matrix profile is runtime-only state — the daemon reports it in
``State.matrix_profile`` and the config XML records the selection nowhere
(hqplayerd-readme.txt §1.12) — so the config the lane uploads to ``POST
/restore`` has to carry that profile's matrix as the LIVE ``<matrix>``, or the
self-restarting daemon comes back running something the user never chose.

Both lanes are real here: the 4321 fake reports the active profile over a real
socket, the 8088 fake receives the restore and re-reads the uploaded config with
its own adopter. The live rows are read back off the fake's adopted state, at a
gain no default in either fake produces.
"""

from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from conftest import DaemonFactory, ManagerFactory
from fixtures_daemons import REPLY_TIMEOUT

from hqptuner.core.manager import ConnectionManager
from hqptuner.engine.control import ControlClient
from hqptuner.lanes.http import restore
from hqptuner.lanes.http.restore import RestoreOutcome
from hqptuner.presets.presetfields import restore_hooks

#: The rows "Night" stores in the config file: one row, at a gain neither fake's
#: default pipeline carries, so an unmaterialized apply cannot read as a pass.
NIGHT_ROWS = [{"gain": "-7", "mixdown": "0", "process": "", "source": "1"}]

#: The live matrix's own rows, at a gain that is neither the fake's default (0)
#: nor Night's (-7): "the live rows were kept" has to be distinguishable from
#: "the live rows were wiped", which the fake's adopter reads back as the default.
LIVE_ROWS = [
    {"gain": "-2", "mixdown": "0", "process": "", "source": "0"},
    {"gain": "-2", "mixdown": "1", "process": "", "source": "1"},
]

#: A manager on both fakes.
RunningProfile = Callable[[str], Awaitable[ConnectionManager]]


@pytest.fixture
def running_profile(
    daemon: DaemonFactory,
    http_daemon: dict[str, Any],
    http_manager_factory: ManagerFactory,
) -> RunningProfile:
    """A manager on the 8088 fake that has read the named profile as active off the 4321 fake, over a real socket.

    The manager is never run: the reading the connect body would take is taken by hand, which leaves the apply with
    no control connection to redial, so every wait for Ready ends at its window on the virtual clock."""

    async def build(active: str) -> ConnectionManager:
        port, _log, _state = await daemon(matrix_profile=active, _profile_names=active)
        manager = http_manager_factory(
            http_daemon,
            hqp_host="127.0.0.1",
            hqp_control_port=port,
            hqp_http_port=http_daemon["_port"],
        )
        client = ControlClient("127.0.0.1", port, timeout=REPLY_TIMEOUT)
        await client.connect()
        try:
            manager.readings.take_engine(manager.phase.standing.generation, state=await client.get_state())
        finally:
            await client.close()
        return manager

    return build


def with_night(http_daemon: dict[str, Any]) -> None:
    """The config file carries a saved "Night" whose rows differ from the live ones."""
    http_daemon["_profiles"] = {"Night": {"rows": NIGHT_ROWS, "plugins": []}}
    http_daemon["_pipelines"] = [dict(row) for row in LIVE_ROWS]


# --- the active profile is in the config: its matrix goes live ----------------


async def test_an_apply_under_an_active_profile_still_applies_the_staged_edit(
    running_profile: RunningProfile, http_daemon: dict[str, Any]
) -> None:
    with_night(http_daemon)
    manager = await running_profile("Night")
    await manager.applyops.apply({}, {"title": "Renamed"})
    assert http_daemon["title"] == "Renamed"


async def test_an_apply_under_an_active_profile_reports_applied(
    running_profile: RunningProfile, http_daemon: dict[str, Any]
) -> None:
    with_night(http_daemon)
    manager = await running_profile("Night")
    assert (
        await restore.apply(manager, {"title": "Renamed"}, restore_hooks(manager))
    ).outcome is RestoreOutcome.APPLIED


# --- a profile only the daemon knows: nothing to adopt, and no failure --------
#
# hqplayerd never persists a profile saved through its own /matrix route, so a
# daemon can report one active that the config file has never heard of. That is
# an ordinary state, not an error: the apply proceeds on the live matrix.


async def test_an_apply_under_a_profile_the_config_lacks_still_reports_applied(
    running_profile: RunningProfile, http_daemon: dict[str, Any]
) -> None:
    with_night(http_daemon)
    manager = await running_profile("Ghost")
    assert (
        await restore.apply(manager, {"title": "Renamed"}, restore_hooks(manager))
    ).outcome is RestoreOutcome.APPLIED


async def test_an_apply_under_a_profile_the_config_lacks_keeps_the_live_rows(
    running_profile: RunningProfile, http_daemon: dict[str, Any]
) -> None:
    with_night(http_daemon)
    manager = await running_profile("Ghost")
    await manager.applyops.apply({}, {"title": "Renamed"})
    assert http_daemon["_pipelines"][0]["gain"] == "-2"
