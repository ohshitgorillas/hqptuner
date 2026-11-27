"""The junk-filter advisor and auto-pilot behind ``Config.advisor_enabled``.

With the advisor off, auto-pilot is inert: its stored switch is not reported
and the switch writes nothing. The metering reader runs either way, and
its recommendation is served only while the advisor is on. Each case runs the
same wire traffic with the advisor on and off and reads one surface back, so
the two readings differ on the flag alone.

The auto-pilot store is seeded on before the app starts, because that is the
state a user who switched it on carries into a build where the feature is off:
what the file already holds must stay where it is and act on nothing.

The recommendation cases run on a daemon playing a 96 kHz source and a 4322
stream of one single-channel frame (``<4I3fI`` header, four ``f32`` levels in
dBFS, then reals and imaginaries) whose transform carries a -60 dB floor and
one 0 dB bin at ``SPUR_KHZ``: a persistent tone the reader's spur rule reads.
Their auto-pilot store is left unwritten, so nothing engages a filter that
would quiet the note.

The status cases read ``GET /api/status`` once per setting of the flag, on an
app built once for each. The switch is driven at the preset lane's
``switch_autopilot``, the one call every path that writes it, ``POST
/api/autopilot`` included, comes through. The store file is read back with a
plain ``json.loads``; the one key pinned, ``enabled``, is wire contract.
"""

from __future__ import annotations

import contextlib
import json
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Protocol

import fake_http
import fake_metering
import pytest
from apps import closed_port, connection_stands, control_config, served_ceiling, two_lane_config, wait_for_api
from conftest import spawn_threaded_daemon
from fastapi.testclient import TestClient
from virtual_clock import VirtualClock

from hqptuner.api.factory import create_app
from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

SEEDED_ON = {"schema": 1, "enabled": True, "presets": {}}

SOURCE_RATE = 96_000
SPUR_KHZ = 30.0

#: What `State` reports while the engine is playing, the only state in which the reader holds its 4322 socket.
PLAYING = "2"

#: Poll passes a case waits for a recommendation while the advisor is on; it stops at the first one served.
POLLS = 20

#: Poll passes a case lets the reader run before it concludes that none is served while the advisor is off.
QUIET_POLLS = 3


class AdvisorClient(Protocol):
    """The REST app built for one setting of the advisor flag."""

    def __call__(self, *, advisor: bool) -> TestClient: ...


@pytest.fixture(scope="module")
def status(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Iterator[dict[str, Any]]:
    """What `GET /api/status` serves on an app on both fakes with the auto-pilot store seeded on, built for the setting
    of the advisor flag the case names, read once for the module."""
    root = tmp_path_factory.mktemp("advisor-status")
    (root / "autopilot.json").write_text(json.dumps(SEEDED_ON))
    with contextlib.ExitStack() as stack:
        serving = fake_http.spawn(fake_http.state())
        http_daemon = next(serving)
        stack.callback(next, serving, None)
        daemon = spawn_threaded_daemon()
        control_port = next(daemon)
        stack.callback(next, daemon, None)
        cfg = replace(two_lane_config(http_daemon, control_port, root), advisor_enabled=request.param)
        client = stack.enter_context(TestClient(create_app(cfg, VirtualClock())))
        wait_for_api(client, connection_stands)
        data: dict[str, Any] = client.get("/api/status").json()["data"]
        yield data


@pytest.fixture
def spur_client(tmp_path: Path) -> Iterator[AdvisorClient]:
    """The REST surface on a playing daemon and a 4322 stream carrying a spur, built for one setting of the advisor
    flag; torn down clients first, so each reader hangs up before the fakes behind it close."""
    closing = contextlib.ExitStack()
    fakes: list[Iterator[int]] = []

    def build(*, advisor: bool) -> TestClient:
        daemon = spawn_threaded_daemon({"state": PLAYING, "_metadata": f'<metadata samplerate="{SOURCE_RATE}"/>'})
        stream = fake_metering.spawn(
            fake_metering.spur_frame(source_rate=SOURCE_RATE, spur_khz=SPUR_KHZ, transform_time=0.1)
        )
        fakes.extend([daemon, stream])
        cfg = replace(control_config(next(daemon), tmp_path), hqp_metering_port=next(stream), advisor_enabled=advisor)
        client = closing.enter_context(TestClient(create_app(cfg, VirtualClock())))
        wait_for_api(client, connection_stands)
        return client

    yield build
    closing.close()
    for fake in fakes:
        next(fake, None)


def stored_enabled(tmp_path: Path) -> bool | None:
    store: dict[str, Any] = json.loads((tmp_path / "autopilot.json").read_text())
    return store.get("enabled")


@pytest.mark.parametrize(("status", "reported"), [(True, True), (False, False)], indirect=["status"])
def test_status_reports_the_stored_switch_only_while_the_advisor_is_on(
    *, status: dict[str, Any], reported: bool
) -> None:
    assert status["autopilot"] is reported


@pytest.mark.parametrize(("status", "reported"), [(True, True), (False, False)], indirect=["status"])
def test_status_says_whether_the_advisor_is_on(*, status: dict[str, Any], reported: bool) -> None:
    assert status["advisor"] is reported


@pytest.mark.parametrize("status", [True, False], indirect=True)
def test_the_metering_reader_runs_whether_or_not_the_advisor_is_on(*, status: dict[str, Any]) -> None:
    assert status["metering"] is True


@pytest.mark.parametrize(
    ("advisor", "ceiling", "polls"),
    [(True, SPUR_KHZ, POLLS), (False, None, QUIET_POLLS)],
    ids=["True-30.0", "False-None"],
)
def test_status_serves_the_readers_recommendation_only_while_the_advisor_is_on(
    *, spur_client: AdvisorClient, advisor: bool, ceiling: float | None, polls: int
) -> None:
    assert served_ceiling(spur_client(advisor=advisor), polls) == ceiling


@pytest.mark.parametrize(("advisor", "stored"), [(True, False), (False, True)])
def test_the_autopilot_switch_writes_the_store_only_while_the_advisor_is_on(
    *, tmp_path: Path, advisor: bool, stored: bool
) -> None:
    (tmp_path / "autopilot.json").write_text(json.dumps(SEEDED_ON))
    cfg = replace(control_config(closed_port(), tmp_path), advisor_enabled=advisor)
    presetlane.switch_autopilot(ConnectionManager(cfg, clock=VirtualClock()), "switch", enabled=False)
    assert stored_enabled(tmp_path) is stored
