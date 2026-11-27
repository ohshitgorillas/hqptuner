"""The audit route is built once for the process, so what two apps in one process share must not be their logs.

`GET /api/audit` reads the log of the app it is asked through, and exists on an app only when that app's log is on.
These cases build several apps in one process and pin both: each answers its own records, and an app without a log
answers 404 whichever apps were built before it. The apps here never start their lifespan, so they reach no daemon.
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from virtual_clock import VirtualClock

from hqptuner.api.factory import create_app
from hqptuner.config import Config


def bare_app(where: Path, *, log: bool) -> TestClient:
    """An app over files under ``where``, its lifespan never started, so it reaches no daemon and runs no task."""
    where.mkdir()
    cfg = Config(
        hqp_host="127.0.0.1",
        hqp_username="",
        hqp_password="",
        backup_dir=where,
        preset_dir=where / "presets",
        live_preset_file=where / "live-presets.json",
        favorites_file=where / "favorites.json",
        narrowing_file=where / "narrowing.json",
        description_file=where / "descriptions.json",
        matrix_mode_file=where / "matrixmodes.json",
        autopilot_file=where / "autopilot.json",
        connection_file=where / "connection.json",
        debug_log=where / "audit.jsonl" if log else None,
    )
    return TestClient(create_app(cfg, VirtualClock()))


def audited_events(client: TestClient) -> list[str]:
    """The event names ``GET /api/audit`` answers with, oldest first."""
    records: list[dict[str, Any]] = client.get("/api/audit").json()["records"]
    return [record["event"] for record in records]


@pytest.mark.parametrize(("asked", "events"), [("first", ["stage"]), ("second", [])], ids=["first", "second"])
def test_each_app_answers_the_records_of_its_own_log(tmp_path: Path, asked: str, events: list[str]) -> None:
    # two apps with logs on, built one after the other, only the first of which was written to: an app that read
    # the log of whichever app was built first, or last, would answer both with the same records
    clients = {name: bare_app(tmp_path / name, log=True) for name in ("first", "second")}
    clients["first"].post("/api/config/stage", json={"http": {"title": "Renamed"}})
    assert audited_events(clients[asked]) == events


def test_an_app_without_a_log_answers_404_in_a_process_that_built_an_app_with_one(tmp_path: Path) -> None:
    bare_app(tmp_path / "logged", log=True)
    assert bare_app(tmp_path / "unlogged", log=False).get("/api/audit").status_code == 404
