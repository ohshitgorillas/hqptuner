"""The volume trace: what the audit log says about every level HQPTuner sees.

A preset that loads at its startup volume and then jumps to the top of the range
leaves nothing behind today, so this suite drives the real REST surface against
the two fake daemons and reads the log back with a plain ``json.loads`` per line
(``audit_records``), the way ``test_audit_wiring`` does.

Two record shapes are covered, and neither is selected by its event name: an
*observation* is picked out by the checkpoint it names in ``source``
(``config_form``, ``preset.stored``, ``post_apply``), and a *write* by the
``readback`` it carries. Every asserted level is one this suite itself put on
the wire — the level staged, the level posted, or the startup volume the seeded
preset was built with — compared as a number, since the string form of a level
is formatting rather than contract.
"""

from collections.abc import Callable
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from audit_records import records
from audit_scenes import Scenes, audit_rig
from conftest import spawn_threaded_daemon
from fake_config_xml import cfg_xml
from fake_control import DEFAULTS
from fake_http import state

from hqptuner.presets.store.presets import PresetStore

#: The level posted at ``POST /api/volume`` throughout — a half-dB value, so a
#: readback that came back from the engine rather than from the request body is
#: still distinguishable from the daemon's resting ``-10.0``.
POSTED = "-24.5"

#: Where the engine is moved to after that write, with no write behind the move:
#: the shape the brief describes, and what separates the level HQPTuner asked
#: for from the level the engine happens to be reporting.
MOVED = "-40"

Records = list[dict[str, Any]]


# --- reading the volume records back -----------------------------------------


def observations(written: Records, source: str) -> Records:
    """Every volume observation taken at that checkpoint, oldest first."""
    return [rec for rec in written if rec.get("source") == source]


def last_observation(written: Records, source: str) -> dict[str, Any]:
    """The most recent observation at that checkpoint, or an empty record."""
    found = observations(written, source)
    return found[-1] if found else {}


def level(raw: object) -> float | None:
    """A recorded level as a number; ``None`` stays ``None`` (no reading)."""
    return None if raw is None else float(str(raw))


# --- driving the checkpoints, once -------------------------------------------


class Played(NamedTuple):
    """The records each way of reaching the checkpoints wrote to the audit log, one list per drive.

    The drives that begin alike share their first steps, so the list of the longer drive holds the records of the
    shorter one it extends. The first holds the whole log of its app, as every case reads the whole log of its own."""

    two_identical_refreshes: Records
    a_third_refresh_after_the_startup_volume_moved: Records
    two_loads_of_one_preset: Records
    one_load_of_a_preset_started_at_minus_30: Records
    one_load_of_a_preset_started_at_minus_12: Records
    a_load_after_no_write: Records
    a_load_after_a_write_and_a_move: Records


def seed_preset(root: Path, name: str, startup_volume: str) -> None:
    """A stored preset saved off a daemon whose config carried that startup
    volume — a full 6.0.4-shaped snapshot, ``<defaults volume=...>`` and all."""
    PresetStore(root / "presets").save(name, cfg_xml(state(defaults_volume=startup_volume)))


def step(audit_log: Path, drive: Callable[[], None]) -> Records:
    """The records ``drive`` wrote to the log."""
    mark = len(records(audit_log))
    drive()
    return records(audit_log)[mark:]


def play(root: Path) -> Played:
    """Reach the checkpoints on the REST surface on the fake 8088 daemon, then a preset load beside a write on both
    lanes at once, each on an app of its own with its log under ``root``. On the first, two refreshes, a third once the
    daemon's startup volume has moved, a preset loaded at -30 and again, a preset loaded at -12; on the second, a load
    before any write and one after a write the engine then moved off."""
    with audit_rig(root / "refreshed") as rig:
        client, audit_log = rig.client, rig.audit_log

        def refresh() -> None:
            client.post("/api/config/refresh")

        def load() -> None:
            client.post("/api/config/apply", json={"switch_to": "Headphones"})

        def move_then_refresh() -> None:
            rig.http["defaults_volume"] = "-12"
            refresh()

        refresh()
        refresh()
        two_refreshes = records(audit_log)
        third_refresh = two_refreshes + step(audit_log, move_then_refresh)
        seed_preset(rig.root, "Headphones", "-30")
        first_load = step(audit_log, load)
        second_load = step(audit_log, load)
        seed_preset(rig.root, "Headphones", "-12")
        load_at_minus_12 = step(audit_log, load)
    engine = dict(DEFAULTS)
    with audit_rig(root / "written", spawn_threaded_daemon(state=engine)) as rig:
        client, audit_log = rig.client, rig.audit_log
        seed_preset(rig.root, "Headphones", "-30")

        def write_then_move_then_load() -> None:
            client.post("/api/volume", json={"level": POSTED})
            engine["volume"] = MOVED
            load()

        no_write = step(audit_log, load)
        written_first = step(audit_log, write_then_move_then_load)
    return Played(
        two_refreshes,
        third_refresh,
        first_load + second_load,
        first_load,
        load_at_minus_12,
        no_write,
        written_first,
    )


@pytest.fixture
def played(scenes: Scenes) -> Played:
    """The drives, made once for the whole process and read by every case below."""
    return scenes.of(Path(__file__).name, Played, play)


# --- 1. which checkpoints repeat, and which only speak when something moved ---


@pytest.mark.parametrize(
    "drive, source, expected",
    [
        (lambda played: played.two_identical_refreshes, "config_form", 1),
        (lambda played: played.a_third_refresh_after_the_startup_volume_moved, "config_form", 2),
        (lambda played: played.two_loads_of_one_preset, "preset.stored", 2),
    ],
    ids=[
        "two_identical_refreshes-config_form-1",
        "a_third_refresh_after_the_startup_volume_moved-config_form-2",
        "two_loads_of_one_preset-preset.stored-2",
    ],
)
def test_a_checkpoint_records_every_load_and_records_a_form_again_when_it_moved(
    played: Played,
    *,
    drive: Callable[[Played], Records],
    source: str,
    expected: int,
) -> None:
    # a log that change-tests every source records nothing for the second load,
    # which is precisely the recurrence the file exists to catch; a log that
    # never change-tests the form fills with copies of one reading and never
    # marks the moment the startup volume changed under the user
    assert len(observations(drive(played), source)) == expected


# --- 2. what a preset load carried -------------------------------------------


@pytest.mark.parametrize(
    "startup_volume, expected",
    [("-30", -30.0), ("-12", -12.0)],
)
def test_a_preset_load_records_the_startup_volume_the_stored_preset_carries(
    played: Played, *, startup_volume: str, expected: float
) -> None:
    # the checkpoint's name with no volume behind it says a load happened; the
    # question after the bug is what the load carried
    written = (
        played.one_load_of_a_preset_started_at_minus_30
        if startup_volume == "-30"
        else played.one_load_of_a_preset_started_at_minus_12
    )
    assert level(last_observation(written, "preset.stored")["fields"]["defaults_volume"]) == expected


# --- 5. who asked for the volume that is there now ----------------------------


@pytest.mark.parametrize("wrote_first, expected", [(False, None), (True, -24.5)])
def test_an_observation_reports_the_last_level_hqptuner_itself_asked_for(
    played: Played, *, wrote_first: bool, expected: float | None
) -> None:
    # the engine is moved after the write with nothing behind the move, so the
    # level it reports and the level HQPTuner last asked for disagree — which is
    # the whole distinction the field exists to draw
    written = played.a_load_after_a_write_and_a_move if wrote_first else played.a_load_after_no_write
    assert level(last_observation(written, "preset.stored")["last_write"]) == expected
