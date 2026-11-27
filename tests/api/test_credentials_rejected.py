"""Rejected hqplayerd management credentials.

The 8088 config lane needs authentication on every page; the 4321 control lane
needs none. So a daemon that refuses the configured password stays *reachable*
throughout while every config read comes back 403 (`fake_http._auth_refusal`,
the wire verified on 6.0.4). The cases that read the app run it on both fakes at
once: the threaded 4321 daemon plus the fake 8088 daemon whose credential verdict
the test moves mid-run. What a verdict does through the lane alone is read off a
manager on the 8088 fake, with no app and no control daemon.

Poll cycles are counted at the fake rather than waited for on the wall clock:
one cycle reads /config among its pages, so `_settle` spinning until
three cycles' worth of arrivals have landed is a fresh /config verdict whatever
the ordering. An app's history is read by several cases, so each is a
module-scoped fixture driven once."""

import contextlib
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import advance_app, app_manager, connection_stands, phase_is_ready, wait_for_api
from conftest import spawn_threaded_daemon
from fastapi.testclient import TestClient
from narrow import FixtureError
from virtual_clock import VirtualClock

from hqptuner.api.factory import create_app
from hqptuner.conf.httpauth import HttpLaneDeclinedError
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes.http import forms

#: Arrivals at the 8088 lane per poll cycle, measured against the fake: /config,
#: /matrix and /speakers each cycle. Three cycles of them is the settle target.
_PER_CYCLE = 3


@contextlib.contextmanager
def credential_app(
    root: Path, poll_interval: float | None = None, **overrides: object
) -> Iterator[tuple[TestClient, dict[str, Any]]]:
    """The REST app on both fakes at once, handed over with the 8088 daemon's live state dict, and closed on exit
    — assigning `_refuse_auth` or `_down` on it is how a case says the daemon's answer changed with no request
    from the app.

    ``poll_interval`` is the caller's: a case that must be the only traffic on the lane parks the background poll out
    past itself; the rest keep the production pacing and advance the clock through the cycles they need."""
    with contextlib.ExitStack() as stack:
        daemon = spawn_threaded_daemon()
        stack.callback(next, daemon, None)
        http = fake_http.spawn(fake_http.state(**overrides))
        stack.callback(next, http, None)
        state = next(http)
        # Every store this app owns lands under a directory of this scene's own, never the session-wide area
        # conftest's `_state_never_touches_the_repo` hands a bare Config, which outlives the test and is read by
        # everything after it.
        cfg = Config(
            hqp_host="127.0.0.1",
            hqp_control_port=next(daemon),
            hqp_http_port=state["_port"],
            hqp_username="u",
            hqp_password="p",
            alarm_threshold=1.0,
            backup_dir=root / "backups",
            preset_dir=root / "presets",
            live_preset_file=root / "live-presets.json",
            favorites_file=root / "favorites.json",
            narrowing_file=root / "narrowing.json",
            description_file=root / "descriptions.json",
            matrix_mode_file=root / "matrixmodes.json",
            autopilot_file=root / "autopilot.json",
        )
        if poll_interval is not None:
            cfg = replace(cfg, poll_interval=poll_interval)
        yield stack.enter_context(TestClient(create_app(cfg, VirtualClock()))), state


def _connected(client: TestClient) -> None:
    wait_for_api(client, connection_stands)


def _settle(client: TestClient, state: dict[str, Any], cycles: int = 2, polls: int = 20) -> None:
    """Advance the app's clock one poll interval at a time until the 8088 lane
    has taken `cycles` more poll cycles' worth of arrivals, so whatever the
    daemon was just told to answer has been read and recorded.

    Two cycles is the smallest settle that cannot land inside the cycle it is
    waiting on, and the poll bound only turns a lane that stopped polling into
    a loud failure."""
    target = state["_requests"] + cycles * _PER_CYCLE
    interval = app_manager(client).cfg.poll_interval
    for _ in range(polls):
        if state["_requests"] >= target:
            return
        advance_app(client, interval)
    raise FixtureError(reason="the 8088 lane took no further polls")


def _loaded(client: TestClient) -> None:
    """Return once the app's startup load has finished: the phase Ready says the
    app has loaded what a caller reads off it, and the settle `wait_for_api`
    starts with leaves no load in flight, so no archive read of its own is still
    arriving.

    Reachable is the 4321 handshake, which stands before the 8088 lane's loads
    have run, so a case that counts archive fetches off its own request has to
    wait for Ready."""
    wait_for_api(client, phase_is_ready)


#: What `_credentials_ok` reads where health reports no verdict yet: nothing on
#: the 8088 lane has been answered, so the credentials are neither accepted nor refused.
UNREAD = "unread"


def _credentials_ok(client: TestClient) -> bool | str:
    value: bool | None = client.get("/api/health").json().get("credentials_ok")
    return UNREAD if value is None else value


def drive_credentials_history(root: Path) -> dict[str, bool | str]:
    """The verdict health reports along one app's history, the daemon's answers in the order one app meets them, each
    settled before the next: nothing read yet, a read that succeeded, a read the daemon answered 403.

    The control lane carries no authentication and is up the whole way through, so a report sourced from
    reachability cannot tell the last two apart."""
    with credential_app(root, _down=True) as (client, state):
        _connected(client)
        _settle(client, state)
        history = {"unread": _credentials_ok(client)}
        state["_down"] = False
        _settle(client, state)
        history["accepted"] = _credentials_ok(client)
        state["_refuse_auth"] = True
        _settle(client, state)
        history["refused"] = _credentials_ok(client)
        return history


@dataclass(frozen=True)
class RefusedMidPass:
    """An apply the daemon refused the credentials for, where nothing on the lane had recorded the refusal: the title
    still staged afterwards and the status the apply answered with."""

    staged_title: str | None
    status: int


def drive_apply_refused_mid_pass(root: Path) -> RefusedMidPass:
    """The app and its apply's answer, where the daemon starts refusing the credentials after the edit is staged and
    before the apply runs.

    The poll is parked out past the scene, so nothing on the lane has recorded the refusal yet and the apply's own
    fetch is what meets it. The scene waits for the startup load to finish first, so no read of its own is still
    arriving."""
    with credential_app(root, poll_interval=30.0) as (client, state):
        _loaded(client)
        client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
        state["_refuse_auth"] = True
        applied = client.post("/api/config/apply")
        return RefusedMidPass(client.get("/api/config/pending").json()["http"].get("title"), applied.status_code)


@pytest.fixture(scope="module")
def credentials_history(tmp_path_factory: pytest.TempPathFactory) -> dict[str, bool | str]:
    """One app's credential verdicts along its history, driven once for the module."""
    return drive_credentials_history(tmp_path_factory.mktemp("credentials-history"))


@pytest.fixture(scope="module")
def refused_mid_pass(tmp_path_factory: pytest.TempPathFactory) -> RefusedMidPass:
    """The apply the daemon refused the credentials for mid-pass, driven once for the module."""
    return drive_apply_refused_mid_pass(tmp_path_factory.mktemp("refused-mid-pass"))


#: The verdict health reports at each step of an app's history.
VERDICTS = [
    pytest.param("unread", UNREAD, id="unread"),
    pytest.param("accepted", True, id="accepted"),
    pytest.param("refused", False, id="refused"),
]


@pytest.mark.parametrize(("step", "verdict"), VERDICTS)
def test_health_credentials_ok_reports_unknown_then_accepted_then_refused(
    credentials_history: dict[str, bool | str], step: str, *, verdict: bool | str
) -> None:
    assert credentials_history[step] == verdict


@pytest.mark.parametrize(
    ("refuse_first", "verdict"),
    [pytest.param(False, True, id="accepted"), pytest.param(True, False, id="refused")],
)
async def test_a_recorded_credential_verdict_outlives_the_daemon_going_down(
    http_manager: ConnectionManager, http_daemon: dict[str, Any], *, refuse_first: bool, verdict: bool
) -> None:
    # A restore restarts the daemon, so the lane answers 503 on every path for a
    # window after every write. That is not a credential verdict: the verdict
    # already recorded must survive it rather than being cleared by the poll
    # that could not ask.
    await forms.refresh(http_manager)
    if http_manager.readings.credentials_ok is not True:
        raise FixtureError(reason="the lane never accepted the credentials it started with")
    http_daemon["_refuse_auth"] = refuse_first
    await forms.refresh(http_manager)
    http_daemon["_down"] = True
    await forms.refresh(http_manager)
    assert http_manager.readings.credentials_ok is verdict


@pytest.mark.parametrize(
    ("recorded", "fetches"), [pytest.param(True, 0, id="recorded-0"), pytest.param(False, 1, id="unrecorded-1")]
)
async def test_a_persistent_apply_fetches_the_archive_once_at_most_when_credentials_are_refused(
    http_manager: ConnectionManager, http_daemon: dict[str, Any], *, recorded: bool, fetches: int
) -> None:
    # The archive fetch is what says the apply reached the write path: the poll
    # cycle never asks for it. A refusal the lane has already recorded is caught
    # ahead of the path and fetches nothing; one first met inside the apply costs
    # exactly the fetch that met it, not the three passes the retry loop spends
    # on a post-restart transient.
    #
    # The recorded case lets a poll's pass over the pages meet the 403 and checks
    # that it did; the unrecorded case lets the pass be answered and starts
    # refusing after it, so nothing on the lane has met the 403 when the apply
    # begins.
    http_daemon["_refuse_auth"] = recorded
    await forms.refresh(http_manager)
    if http_manager.readings.credentials_ok is not (not recorded):
        raise FixtureError(
            reason="the lane's verdict is not the one this case sets itself up on: a pass met the 403 or it did not"
        )
    http_daemon["_refuse_auth"] = True
    before = http_daemon["_backup_reads"]
    with contextlib.suppress(HttpLaneDeclinedError):
        await http_manager.applyops.apply({}, {"title": "Renamed"})
    assert http_daemon["_backup_reads"] - before == fetches


def test_a_persistent_apply_refused_for_credentials_keeps_the_staged_edit(
    refused_mid_pass: RefusedMidPass,
) -> None:
    # `store.clear()`, which would drop the staged edit, runs only after a
    # successful apply, never reached here.
    assert refused_mid_pass.staged_title == "Renamed"


#: The status the API gives the `credentials_refused` code.
SERVICE_UNAVAILABLE = 503


def test_a_persistent_apply_whose_fetch_meets_a_refused_credential_is_unavailable(
    refused_mid_pass: RefusedMidPass,
) -> None:
    assert refused_mid_pass.status == SERVICE_UNAVAILABLE
