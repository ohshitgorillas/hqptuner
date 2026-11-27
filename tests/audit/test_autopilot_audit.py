"""Auto-pilot's three off-switches, and the acting loop, in the audit log.

Auto-pilot is one stored flag a background task acts on, and three different code
paths can turn it off: the user's own switch, a hand write of the junk filter on
the live lane, and loading a config preset the store holds no flag for. A user
who finds the switch off has no way to tell which of the three did it unless the
log says so, which is what ``source`` on the ``autopilot.set`` record is for.

Every case here drives the real REST route or the real ops entry point — never
``AuditLog``'s emitter methods, which would only assert the arguments the test
itself passed. The log is read back with a plain ``json.loads`` per line, the way
``test_audit_wiring`` reads it: a record only its own reader can parse is not a
forensic record.

The route cases run on both lanes at once, because a live junk-filter write needs
the 4321 control daemon and a config write needs the 8088 one. A config-preset load
runs at the lane below the route, the preset lane on a manager over the 8088 daemon:
the source it records is the preset lane's, and the route adds nothing to it.
"""

import asyncio
import contextlib
from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any, NamedTuple

import fake_http
import pytest
from apps import connection_stands, two_lane_config, wait_for_api
from audit_records import records
from conftest import spawn_threaded_daemon
from fake_config_xml import cfg_xml
from fake_http import state
from fastapi.testclient import TestClient
from virtual_clock import VirtualClock

from hqptuner.api.factory import create_app
from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager
from hqptuner.presets import presetlane
from hqptuner.presets.store.presets import PresetStore

#: The volume trace's records all carry a `volume.`-prefixed event, and it takes
#: its observations on checkpoints across the app rather than on this suite's
#: subject.
VOLUME_EVENT_PREFIX = "volume."

Records = list[dict[str, Any]]


# --- reading the log back, independently of the module that writes it ---------
#
# `records` is the shared reader in tests/support/audit_records.py. What is local
# here is what each step of the one play below left in the log: the records it
# wrote, oldest first, and the helpers that pick among them.


def highest_seq(path: Path) -> int:
    """The newest record's ``seq``, or 0 for a log nothing has written yet — a
    mark taken before the write a step is actually interested in."""
    return max((int(record["seq"]) for record in records(path)), default=0)


def last(written: Records, event: str) -> dict[str, Any]:
    """The newest of the step's records of that event, or an empty one if none came."""
    matching = [record for record in written if record.get("event") == event]
    return matching[-1] if matching else {}


def events_excluding_volume(written: Records) -> list[str]:
    """The events a step recorded with the volume trace's own records dropped. The trace
    observes the volume at checkpoints of its own choosing, on paths that have
    nothing to do with auto-pilot's off-switches; a case about those switches
    sets its records aside rather than pinning where it happens to fire."""
    events = (str(record.get("event")) for record in written)
    return [event for event in events if not event.startswith(VOLUME_EVENT_PREFIX)]


def first(written: Records, event: str) -> dict[str, Any]:
    """The first of the step's records of that event, or an empty one if none
    came. Every step's records are only what that step wrote, so a switch-on
    that recorded its own `autopilot.set` with the same `switch` source cannot
    answer for a switch-off that recorded nothing at all."""
    for record in written:
        if record.get("event") == event:
            return record
    return {}


# --- the app: both lanes, with auto-pilot and the audit log in a directory of its own --


class SwitchedOff(NamedTuple):
    """What a switch-off of auto-pilot wrote to the audit log from a state that was on, and what a second one wrote."""

    from_on: Records
    from_off: Records


def seed_config_preset(root: Path, name: str) -> None:
    """A stored config preset written straight into the preset store, so the
    auto-pilot store holds no flag for it — the pre-auto-pilot preset."""
    PresetStore(root / "presets").save(name, cfg_xml(state(title="Office desk")))


def switch(client: TestClient, *, enabled: bool) -> None:
    client.post("/api/autopilot", json={"enabled": enabled})


def step(audit_log: Path, drive: Callable[[], None]) -> Records:
    """The records ``drive`` wrote to the log."""
    mark = highest_seq(audit_log)
    drive()
    return [record for record in records(audit_log) if int(record["seq"]) > mark]


@contextlib.contextmanager
def standing_app(root: Path) -> Iterator[tuple[TestClient, Path]]:
    """The REST surface on both fakes at once, control on the threaded 4321 daemon and config on the 8088 one, with
    every store under ``root``; the app and both fakes are closed on exit. Yields the client and the audit log."""
    audit_log = root / "audit.jsonl"
    with contextlib.ExitStack() as stack:
        serving = fake_http.spawn(fake_http.state())
        http_daemon = next(serving)
        stack.callback(next, serving, None)
        ports = spawn_threaded_daemon()
        control_port = next(ports)
        stack.callback(next, ports, None)
        cfg = replace(two_lane_config(http_daemon, control_port, root), debug_log=audit_log)
        client = stack.enter_context(TestClient(create_app(cfg, VirtualClock())))
        wait_for_api(client, connection_stands)
        yield client, audit_log


@pytest.fixture(scope="module")
def standing(tmp_path_factory: pytest.TempPathFactory) -> Iterator[tuple[TestClient, Path]]:
    """One app on both fakes, standing for the module, and its audit log. Every scene on it sets the state of
    auto-pilot it starts from and reads only the records its own step wrote, so a scene's answer does not depend on
    which scene ran before it."""
    with standing_app(tmp_path_factory.mktemp("standing")) as pair:
        yield pair


@pytest.fixture(scope="module")
def switched_off(standing: tuple[TestClient, Path]) -> SwitchedOff:
    """Auto-pilot switched on and then off, and off again, driven once for the module."""
    client, audit_log = standing
    switch(client, enabled=True)
    from_on = step(audit_log, lambda: switch(client, enabled=False))
    from_off = step(audit_log, lambda: switch(client, enabled=False))
    return SwitchedOff(from_on, from_off)


@pytest.fixture(scope="module")
def junk_written(standing: tuple[TestClient, Path]) -> Records:
    """Auto-pilot switched on and the junk filter then written by hand, driven once for the module."""
    client, audit_log = standing

    def junk_write() -> None:
        switch(client, enabled=True)
        client.post("/api/config/live", json={"fields": {"junk_filter": "1"}})

    return step(audit_log, junk_write)


@pytest.fixture(scope="module")
def main_filter_written(standing: tuple[TestClient, Path]) -> Records:
    """The main filter written by hand with auto-pilot on, driven once for the module."""
    client, audit_log = standing
    switch(client, enabled=True)
    return step(audit_log, lambda: client.post("/api/config/live", json={"fields": {"filter": "25"}}))


async def load_the_preset(root: Path, audit_log: Path) -> Records:
    """A manager on the fake 8088 daemon, auto-pilot on, then the stored config preset ``Office`` loaded into it."""
    serving = fake_http.spawn(fake_http.state())
    http_daemon = next(serving)
    http = HttpConfigClient("127.0.0.1", http_daemon["_port"], "u", "p")
    cfg = Config(
        alarm_threshold=1.0,
        backup_dir=root,
        preset_dir=root / "presets",
        live_preset_file=root / "live-presets.json",
        autopilot_file=root / "autopilot.json",
        advisor_enabled=True,
        debug_log=audit_log,
    )
    manager = ConnectionManager(cfg, http, VirtualClock())
    try:
        seed_config_preset(root, "Office")
        presetlane.switch_autopilot(manager, "switch", enabled=True)
        mark = highest_seq(audit_log)
        await presetlane.load(manager, "Office")
        return [record for record in records(audit_log) if int(record["seq"]) > mark]
    finally:
        await manager.aclose()
        await http.aclose()
        next(serving, None)


@pytest.fixture(scope="module")
def preset_loaded(tmp_path_factory: pytest.TempPathFactory) -> Records:
    """A config preset the auto-pilot store holds no flag for, loaded into a manager with auto-pilot on, driven once
    for the module."""
    root = tmp_path_factory.mktemp("preset-loaded")
    return asyncio.run(load_the_preset(root, root / "audit.jsonl"))


# --- the switch ---------------------------------------------------------------


def test_switching_auto_pilot_off_records_the_switch_as_the_source(switched_off: SwitchedOff) -> None:
    # the question the record exists to answer: which of the three paths did it.
    # Read from what the switch-off itself wrote, never off the newest record:
    # switching ON records its own `switch` record, which would answer this case
    # for a build where switching off recorded nothing.
    assert first(switched_off.from_on, "autopilot.set")["source"] == "switch"


@pytest.mark.parametrize(("already_off", "expected"), [(False, True), (True, False)], ids=["was_on", "already_off"])
def test_switching_off_records_the_previous_state_whether_it_was_on_or_already_off(
    switched_off: SwitchedOff, *, already_off: bool, expected: bool
) -> None:
    # what it was before, not only what it became: a record of the new state
    # alone cannot tell a real change from a switch that was already off. The
    # pairing case: an implementation that never reads the store and writes
    # `previous` as the negation of what was asked for answers True for both,
    # and only a switch-off against an already-off store tells them apart.
    off = switched_off.from_off if already_off else switched_off.from_on
    assert first(off, "autopilot.set")["previous"] is expected


# --- a live write of the junk filter -----------------------------------------


def test_a_live_junk_filter_write_records_the_live_write_source(junk_written: Records) -> None:
    # the user reached for the junk filter by hand, which takes auto-pilot off
    # its own control; nothing in the UI announces it, so the log is the trace
    assert last(junk_written, "autopilot.set")["source"] == "live.write"


@pytest.mark.parametrize(("record_of", "expected"), [(first, True), (last, False)], ids=["switch", "junk_write"])
def test_a_live_junk_filter_write_records_autopilot_as_left_off_but_the_switch_as_asked(
    junk_written: Records, *, record_of: Callable[[Records, str], dict[str, Any]], expected: bool
) -> None:
    # the step switches auto-pilot on and then writes the junk filter by hand, so its first record is the switch as
    # asked and its last is the write that took auto-pilot off its own control
    assert record_of(junk_written, "autopilot.set")["enabled"] is expected


def test_a_live_write_that_is_not_the_junk_filter_records_no_autopilot_set(main_filter_written: Records) -> None:
    # auto-pilot survives a main-filter write, so there is nothing to record;
    # a log that recorded one anyway would name a change that never happened.
    # Asserted as the write's own record ALONE rather than as an absence: a
    # write the daemon never accepted would satisfy an absence for free. The
    # volume trace's records are set aside first, so the list stays positive
    # without pinning a second subsystem's checkpoints.
    assert events_excluding_volume(main_filter_written) == ["live.write"]


# --- loading a config preset the auto-pilot store never recorded -------------


def test_loading_a_config_preset_with_no_stored_flag_records_its_source(preset_loaded: Records) -> None:
    assert last(preset_loaded, "autopilot.set")["source"] == "preset.load"
