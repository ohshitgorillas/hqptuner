"""The volume trace: what the audit log says about every level HQPTuner sees.

A preset that loads at its startup volume and then jumps to the top of the range
leaves nothing behind today, so this suite drives the real REST surface against
the two fake daemons and reads the log back with a plain ``json.loads`` per line
(``audit_records``), the way ``test_audit_wiring`` does.
The case about the level HQPTuner last asked for runs at the preset lane on a manager over the fake 8088 daemon, whose
engine readings it takes by hand: a load there reads the same memory the route's does.

Two record shapes are covered, and neither is selected by its event name: an
*observation* is picked out by the checkpoint it names in ``source``
(``config_form``, ``preset.stored``, ``post_apply``), and a *write* by the
``readback`` it carries. Every asserted level is one this suite itself put on
the wire — the level staged, the level posted, or the startup volume the seeded
preset was built with — compared as a number, since the string form of a level
is formatting rather than contract.
"""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from audit_records import records
from audit_scenes import Rig, audit_rig, preset_lane_manager
from fake_config_xml import cfg_xml
from fake_control import DEFAULTS
from fake_http import state

from hqptuner import voltrace
from hqptuner.presets import presetlane
from hqptuner.presets.store.presets import PresetStore

#: The level posted at ``POST /api/volume`` throughout — a half-dB value, so a
#: readback that came back from the engine rather than from the request body is
#: still distinguishable from the daemon's resting ``-10.0``.
POSTED = "-24.5"

#: Where the engine is moved to after that write, with no write behind the move:
#: the shape the brief describes, and what separates the level HQPTuner asked
#: for from the level the engine happens to be reporting.
MOVED = "-40"

#: The generation the engine readings the cases take are stamped with.
ENGINE_GENERATION = 0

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


class Refreshed(NamedTuple):
    """The whole audit log of an app after two identical refreshes, and after a third once the daemon's startup volume
    had moved."""

    two_identical: Records
    a_third_after_the_startup_volume_moved: Records


class Loaded(NamedTuple):
    """What a preset load wrote to the audit log: the records of the first load, those of every load made, and the
    startup volume the stored preset carries."""

    first: Records
    every: Records
    startup_volume: float


def seed_preset(root: Path, name: str, startup_volume: str) -> None:
    """A stored preset saved off a daemon whose config carried that startup
    volume — a full 6.0.4-shaped snapshot, ``<defaults volume=...>`` and all."""
    PresetStore(root / "presets").save(name, cfg_xml(state(defaults_volume=startup_volume)))


def step(audit_log: Path, drive: Callable[[], None]) -> Records:
    """The records ``drive`` wrote to the log."""
    mark = len(records(audit_log))
    drive()
    return records(audit_log)[mark:]


@pytest.fixture(scope="module")
def refreshed(tmp_path_factory: pytest.TempPathFactory) -> Refreshed:
    """Two refreshes on an app of its own on the fake 8088 daemon, and a third once the daemon's startup volume has
    moved, driven once for the module."""
    with audit_rig(tmp_path_factory.mktemp("refreshed")) as rig:
        client, audit_log = rig.client, rig.audit_log

        def refresh() -> None:
            client.post("/api/config/refresh")

        def move_then_refresh() -> None:
            rig.http["defaults_volume"] = "-12"
            refresh()

        refresh()
        refresh()
        two_identical = records(audit_log)
        third = two_identical + step(audit_log, move_then_refresh)
    return Refreshed(two_identical, third)


#: A stored preset's startup volume as seeded, the number it is read back as, and how many times it is loaded.
LOADS = [pytest.param(("-30", -30.0, 2), id="-30"), pytest.param(("-12", -12.0, 1), id="-12")]


@pytest.fixture(scope="module")
def loading_rig(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Rig]:
    """One app on the fake 8088 daemon, standing for the module. Every load on it seeds the preset it loads and reads
    only the records its own step wrote, so a load's answer does not depend on which load ran before it."""
    with audit_rig(tmp_path_factory.mktemp("loading")) as rig:
        yield rig


@pytest.fixture(scope="module", params=LOADS)
def loaded(request: pytest.FixtureRequest, loading_rig: Rig) -> Loaded:
    """A stored preset seeded with each startup volume and loaded, each driven once for the module."""
    seeded, startup_volume, times = request.param
    seed_preset(loading_rig.root, "Headphones", seeded)

    def load() -> None:
        loading_rig.client.post("/api/config/apply", json={"switch_to": "Headphones"})

    first = step(loading_rig.audit_log, load)
    every = first + [record for _ in range(times - 1) for record in step(loading_rig.audit_log, load)]
    return Loaded(first, every, startup_volume)


async def last_write_observed_on_a_load(root: Path, *, wrote_first: bool) -> object:
    """The ``last_write`` the ``preset.stored`` checkpoint of a preset load carries, on a manager over the fake 8088
    daemon whose engine reads its resting volume; with ``wrote_first`` HQPTuner asked for a volume before the load and
    the engine then moved off it with no write behind the move."""
    async with preset_lane_manager(root) as manager:
        seed_preset(root, "Headphones", "-30")
        manager.readings.take_engine(ENGINE_GENERATION, state={"volume": DEFAULTS["volume"]})
        if wrote_first:
            voltrace.write(manager, "api.volume", POSTED, POSTED, ok=True)
            manager.readings.take_engine(ENGINE_GENERATION, state={"volume": MOVED})
        await presetlane.load(manager, "Headphones")
        return last_observation(records(root / "audit.jsonl"), "preset.stored")["last_write"]


# --- 1. which checkpoints repeat, and which only speak when something moved ---


@pytest.mark.parametrize(
    "pick, expected",
    [
        (lambda refreshed: refreshed.two_identical, 1),
        (lambda refreshed: refreshed.a_third_after_the_startup_volume_moved, 2),
    ],
    ids=["two_identical_refreshes-config_form-1", "a_third_refresh_after_the_startup_volume_moved-config_form-2"],
)
def test_a_checkpoint_records_a_form_again_when_it_moved_and_not_when_it_did_not(
    refreshed: Refreshed,
    *,
    pick: Callable[[Refreshed], Records],
    expected: int,
) -> None:
    # a log that never change-tests the form fills with copies of one reading and never marks the moment the
    # startup volume changed under the user
    assert len(observations(pick(refreshed), "config_form")) == expected


@pytest.mark.parametrize("loaded", [LOADS[0]], indirect=True)
def test_a_checkpoint_records_every_load_of_a_preset(loaded: Loaded) -> None:
    # a log that change-tests every source records nothing for the second load, which is precisely the recurrence the
    # file exists to catch
    assert len(observations(loaded.every, "preset.stored")) == 2


# --- 2. what a preset load carried -------------------------------------------


def test_a_preset_load_records_the_startup_volume_the_stored_preset_carries(loaded: Loaded) -> None:
    # the checkpoint's name with no volume behind it says a load happened; the
    # question after the bug is what the load carried
    assert level(last_observation(loaded.first, "preset.stored")["fields"]["defaults_volume"]) == loaded.startup_volume


# --- 5. who asked for the volume that is there now ----------------------------


@pytest.mark.parametrize("wrote_first, expected", [(False, None), (True, -24.5)])
async def test_an_observation_reports_the_last_level_hqptuner_itself_asked_for(
    tmp_path: Path, *, wrote_first: bool, expected: float | None
) -> None:
    # the engine is moved after the write with nothing behind the move, so the
    # level it reports and the level HQPTuner last asked for disagree — which is
    # the whole distinction the field exists to draw
    assert level(await last_write_observed_on_a_load(tmp_path, wrote_first=wrote_first)) == expected
