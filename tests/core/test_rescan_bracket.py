"""The rescan bracket a builder check runs inside: a device rescan, an observation, the live settings put back.

A rescan stops the engine, and the engine comes back on the config file, which never learned a live-routed setting.
Each scene runs a manager over the fake Control API daemon and the fake 8088 daemon at once, driven once for the module
and read by several cases. The 8088 fake's rescan and restore hooks are where the engine restarts and drops its live
settings, the way a real one would; the Control API fake's State is what says whether they were put back.
"""

import asyncio
import functools
from dataclasses import dataclass
from pathlib import Path

import fake_http
import pytest
from apps import settled
from fake_control import DEFAULTS, restart_into, serve_shared
from fixtures_daemons import ManagerRig
from virtual_clock import VirtualClock

from hqptuner.core.checks import checkbracket, rescanbracket
from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes.live.lane import LiveApplyReport
from hqptuner.lanes.writer import LiveWriteOk

#: What the engine runs before the rescan: a filter, adaptive volume on and a matrix profile.
LIVE = {"filter1x": "3", "adaptive": "1", "matrix_profile": "Default"}
#: What it runs after the rescan stopped it: the config file's values, where the file never learned the above.
DROPPED = {"filter1x": "0", "adaptive": "0", "matrix_profile": ""}
NAA = "S99/hw:CARD=Fresh,DEV=0"


@dataclass(frozen=True)
class Scene:
    """What a driven scene left behind: the rescans the 8088 fake was asked for, what the rescan's observation saw, the
    order the observations ran in, the report the rescan bracket answered and the engine's State at the end."""

    rescans: int
    offered: list[str]
    events: list[str]
    restored: LiveApplyReport | None
    engine: dict[str, str]


def offered(mgr: ConnectionManager) -> list[str]:
    """The ``net_device`` listings the refreshed ``/config`` form offers."""
    form = mgr.readings.config_form
    fields = form["fields"] if form else []
    return [option["value"] for field in fields if field["name"] == "net_device" for option in field.get("options", [])]


async def drive(root: Path, file_mode: str, engine: dict[str, str], *, with_restore: bool) -> Scene:
    """Rescan on a manager standing on an engine that runs ``engine`` and restarts onto a config file whose mode is
    ``file_mode``, alone or started together with a restore bracket."""
    clock = VirtualClock()
    rig = ManagerRig(clock, root)
    state = {**DEFAULTS, **engine}
    control = await asyncio.start_server(functools.partial(serve_shared, state=state), "127.0.0.1", 0)
    try:
        lane = rig.serve(fake_http.state())
        rescans: list[None] = []

        def rescan() -> None:
            rescans.append(None)
            state.update(DROPPED)
            restart_into(state, file_mode, "0", "0")
            lane["_net_endpoints"] = [*lane["_net_endpoints"], NAA]

        lane["_on_refresh"] = rescan
        lane["_on_restore"] = lambda: restart_into(state, file_mode, "0", "0")
        mgr = rig.start(int(control.sockets[0].getsockname()[1]), lane)
        await settled(clock)
        events: list[str] = []

        async def observed(name: str) -> list[str]:
            events.append(f"{name} in")
            await asyncio.sleep(0)
            events.append(f"{name} out")
            return offered(mgr)

        rescanned = rescanbracket.run(mgr, lambda: observed("rescan"))
        if with_restore:
            answered, _checked = await asyncio.gather(
                rescanned, checkbracket.run(mgr, {"title": "Probe"}, lambda: observed("restore"))
            )
        else:
            answered = await rescanned
        return Scene(len(rescans), answered.answer, events, answered.restored, dict(state))
    finally:
        await rig.close()
        control.close()
        await control.wait_closed()


@pytest.fixture(scope="module")
def together(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A rescan on an engine running live settings, started together with a restore bracket."""
    return asyncio.run(drive(tmp_path_factory.mktemp("together"), "pcm", LIVE, with_restore=True))


@pytest.fixture(scope="module")
def chainless(tmp_path_factory: pytest.TempPathFactory) -> Scene:
    """A rescan on an engine whose chain is unknown: ``[source]`` with nothing playing, restarting onto ``[source]``."""
    engine = {"mode": "0", "_active_mode": "", **LIVE}
    return asyncio.run(drive(tmp_path_factory.mktemp("chainless"), "source", engine, with_restore=False))


def test_one_rescan_reaches_the_daemon_and_the_observation_sees_the_refreshed_forms(together: Scene) -> None:
    assert (together.rescans, NAA in together.offered) == (1, True)


def test_the_live_settings_the_rescan_dropped_are_put_back_and_the_report_says_each_read_back(together: Scene) -> None:
    report = together.restored
    assert (
        {key: together.engine[key] for key in LIVE},
        report is not None and report.live != [] and all(isinstance(entry, LiveWriteOk) for entry in report.live),
    ) == (LIVE, True)


def test_a_rescan_and_a_restore_bracket_started_together_run_one_after_the_other(together: Scene) -> None:
    assert [event.split()[0] for event in together.events] in (
        ["rescan", "rescan", "restore", "restore"],
        ["restore", "restore", "rescan", "rescan"],
    )


def test_an_engine_whose_chain_is_unknown_is_rescanned(chainless: Scene) -> None:
    assert (chainless.rescans, NAA in chainless.offered) == (1, True)


def test_an_engine_whose_chain_is_unknown_has_nothing_put_back(chainless: Scene) -> None:
    assert (chainless.restored, {key: chainless.engine[key] for key in DROPPED}) == (None, DROPPED)
