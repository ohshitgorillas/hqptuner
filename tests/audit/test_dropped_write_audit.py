"""A live write whose control connection dies before its readback still leaves its audit row.

Every attempted live write is supposed to be on the record, including one whose
connection died, with what is known at that point: the setting, the value sent,
and that nothing came back to verify it. Each case drives the real REST surface
against a threaded fake 4321 daemon whose setter is answered, after which the
next ``State`` is received and the connection dropped under it (the fake's
``_close`` knob, armed by a hook on the setter's arrival so every read before the
write is answered normally). The rows are read back over ``GET /api/audit``,
whose ``fields`` bag is the event vocabulary's public shape.
"""

from collections.abc import Callable
from typing import Any, NamedTuple

import pytest
from audit_scenes import ControlRig
from fake_control import OnNextArrival
from fastapi.testclient import TestClient

#: The command a write is read back by, which the fake drops the connection on.
READBACK = "State"

#: The level written, inside the fake's default volume range and off its resting -10.0.
LEVEL = "-24.5"

#: A noise-shaper index the fake's State reports back as written.
SHAPER = "5"

#: A main-filter value the live route accepts.
FILTER = "25"

LIVE_WRITE = "live.write"
VOLUME_WRITE = "volume.write"


class Drive(NamedTuple):
    """One way to reach the live lane: the setter command it puts on the wire, and
    the REST calls that put it there."""

    setter: str
    run: Callable[[TestClient], None]


def live_batch_filter(client: TestClient) -> None:
    client.post("/api/config/live", json={"fields": {"filter": FILTER}})


def staged_apply_shaper(client: TestClient) -> None:
    client.post("/api/config/stage", json={"live": {"shaper": {"value": SHAPER}}})
    client.post("/api/config/apply")


def volume_endpoint(client: TestClient) -> None:
    client.post("/api/volume", json={"level": LEVEL})


def staged_apply_volume(client: TestClient) -> None:
    client.post("/api/config/stage", json={"live": {"volume": {"value": LEVEL}}})
    client.post("/api/config/apply")


class Played(NamedTuple):
    """What one write left behind: the commands the daemon received, in order, and the records ``GET /api/audit``
    returned once the write was made."""

    commands: list[str]
    audit: list[dict[str, Any]]


def play(rig: ControlRig, drive: Drive, *, drop: bool) -> Played:
    """Make ``drive``'s write on the rig's app and daemon, and read what it left behind. With ``drop`` the connection
    dies on the first ``State`` after the setter arrives; without it every command is answered, the same write
    with its readback arriving. The rig is put back to its start when the play is done."""

    def arm() -> None:
        rig.engine["_close"] = READBACK

    with rig.used():
        if drop:
            rig.hooks[drive.setter] = OnNextArrival(arm)
        drive.run(rig.client)
        commands = [name for name, _attrs in list(rig.log)]
        return Played(commands, rig.client.get("/api/audit").json()["records"])


class Written(NamedTuple):
    """One way of writing on the rig, whether the connection died on its readback, and what the write left behind."""

    drive: Drive
    drop: bool
    played: Played


#: Whether the connection dies on the write's readback, and the id that says so.
DROPPED, ANSWERED = True, False

#: What a reading returns when the write left no row at all, distinct from every
#: value a row's ``ok`` or ``readback`` can hold.
NO_ROW = "no row"


def rows_of_a_write(written: Written, event: str) -> list[dict[str, Any]] | None:
    """The ``fields`` of every ``event`` row ``GET /api/audit`` returned after the
    write, or None when the setter never went out or no ``State`` followed it,
    so a drop would not have been the readback's."""
    names = written.played.commands
    if written.drive.setter not in names or READBACK not in names[names.index(written.drive.setter) :]:
        return None
    return [dict(record["fields"]) for record in written.played.audit if record["event"] == event]


def count_of_rows(written: Written, event: str) -> int | None:
    rows = rows_of_a_write(written, event)
    return None if rows is None else len(rows)


def recorded(written: Written, event: str, key: str) -> object:
    """What the write's newest ``event`` row carries under ``key``; ``NO_ROW``
    when there is no such row, or the key is absent from it."""
    rows = rows_of_a_write(written, event)
    return rows[-1].get(key, NO_ROW) if rows else NO_ROW


def readback_is_null(written: Written, event: str) -> bool | None:
    """Whether the write's newest ``event`` row carries a null ``readback``; None
    when there is no such row or it has no ``readback`` key at all."""
    value = recorded(written, event, "readback")
    return None if value == NO_ROW else value is None


def readback_level(written: Written) -> float | str | None:
    """The newest ``volume.write`` row's ``readback`` as a number, since the
    string form of a level is formatting rather than contract; ``NO_ROW`` when
    there is none, None when it is null."""
    value = recorded(written, VOLUME_WRITE, "readback")
    return value if value is None or value == NO_ROW else float(str(value))


LIVE_LANE_SETTER_WRITES = {
    "live batch": Drive("SetFilter", live_batch_filter),
    "live half of a staged apply": Drive("SetShaping", staged_apply_shaper),
}

VOLUME_WRITES = {
    "volume endpoint": Drive("Volume", volume_endpoint),
    "staged apply through the live lane": Drive("Volume", staged_apply_volume),
}

#: Each write on each lane, dropped and answered.
LIVE_SCENES = [
    pytest.param((drive, drop), id=f"{name}-{'dropped' if drop else 'answered'}")
    for name, drive in LIVE_LANE_SETTER_WRITES.items()
    for drop in (DROPPED, ANSWERED)
]

VOLUME_SCENES = [
    pytest.param((drive, drop), id=f"{name}-{'dropped' if drop else 'answered'}")
    for name, drive in VOLUME_WRITES.items()
    for drop in (DROPPED, ANSWERED)
]


@pytest.fixture(scope="module", params=LIVE_SCENES)
def live_write(request: pytest.FixtureRequest, control_rig: ControlRig) -> Written:
    """Each write on the live lane's setters, its connection dying on the readback and answered, each driven once for
    the module on the rig, which is put back to its start after each."""
    drive, drop = request.param
    return Written(drive, drop, play(control_rig, drive, drop=drop))


@pytest.fixture(scope="module", params=VOLUME_SCENES)
def volume_write(request: pytest.FixtureRequest, control_rig: ControlRig) -> Written:
    """Each write of the volume, its connection dying on the readback and answered, each driven once for the module
    on the rig, which is put back to its start after each."""
    drive, drop = request.param
    return Written(drive, drop, play(control_rig, drive, drop=drop))


# --- the live lane's setter writes --------------------------------------------


def test_a_live_setter_write_whose_connection_died_before_readback_leaves_its_live_write_row(
    live_write: Written,
) -> None:
    assert count_of_rows(live_write, LIVE_WRITE) == 1


def test_a_live_setter_write_is_recorded_as_verified_only_when_its_readback_arrived(live_write: Written) -> None:
    # a row written as if the readback had confirmed the write is the wrong fix
    # this case exists to catch: the engine never said what it holds
    assert recorded(live_write, LIVE_WRITE, "ok") is (not live_write.drop)


def test_a_live_setter_write_carries_a_null_readback_only_when_its_connection_died_before_it(
    live_write: Written,
) -> None:
    # a readback filled in from the value sent would read as the engine's answer
    assert readback_is_null(live_write, LIVE_WRITE) is live_write.drop


# --- the volume writes --------------------------------------------------------


def test_a_volume_write_whose_connection_died_before_readback_leaves_its_volume_trace_row(
    volume_write: Written,
) -> None:
    assert count_of_rows(volume_write, VOLUME_WRITE) == 1


#: The level the fake reports after an answered ``Volume`` write is the one sent.
SENT_LEVEL = float(LEVEL)


def test_a_volume_write_carries_the_level_read_back_and_none_when_its_connection_died_before_it(
    volume_write: Written,
) -> None:
    # the trace tells a write from an observation by the readback it carries; a
    # readback filled in from the level sent would claim the engine confirmed it
    expected = None if volume_write.drop else SENT_LEVEL
    assert readback_level(volume_write) == expected


# --- a volume write that was never attempted ------------------------------------

#: The setter the volume rides behind in the same staged apply, whose readback
#: the connection dies on before ``Volume`` is ever sent.
EARLIER_SETTER = "SetShaping"
VOLUME_SETTER = "Volume"


def staged_apply_shaper_beside_volume(client: TestClient) -> None:
    client.post("/api/config/stage", json={"live": {"shaper": {"value": SHAPER}, "volume": {"value": LEVEL}}})
    client.post("/api/config/apply")


BESIDE_VOLUME = Drive(EARLIER_SETTER, staged_apply_shaper_beside_volume)


def volume_rows_beside_an_earlier_setting(rig: ControlRig, *, drop: bool) -> int | None:
    """How many ``volume.write`` rows the apply left, or None when the scene did
    not happen as named: the earlier setter never went out, no ``State``
    followed it, or ``Volume`` was sent when the drop should have stopped it, or
    not sent when nothing did."""
    played = play(rig, BESIDE_VOLUME, drop=drop)
    names = played.commands
    if EARLIER_SETTER not in names or READBACK not in names[names.index(EARLIER_SETTER) :]:
        return None
    if (VOLUME_SETTER in names) is drop:
        return None
    return sum(1 for record in played.audit if record["event"] == VOLUME_WRITE)


@pytest.mark.parametrize(("drop", "expected"), [(DROPPED, 0), (ANSWERED, 1)], ids=["never-sent", "sent"])
def test_a_staged_volume_is_traced_only_when_it_was_sent_beside_an_earlier_setting(
    control_rig: ControlRig, *, drop: bool, expected: int
) -> None:
    # only an attempted volume write is traced: a row for the never-sent volume
    # would claim a level went to the engine when the connection died first
    assert volume_rows_beside_an_earlier_setting(control_rig, drop=drop) == expected
