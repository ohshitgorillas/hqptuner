"""``DELETE /api/preset/{name}``: deleting a station over REST.

What a delete removes is ``tests/presets/test_station_delete.py``'s. This file holds the route's answers: the station
deleted and named, a name nobody holds, a name the rule refuses, and a daemon that fails.
"""

from typing import Any

import pytest
from apps import app_manager
from fastapi.testclient import TestClient
from httpx import Response

STATION = "Den"
XML = b"<hqplayer/>"

#: The profile the fake daemon's archive always carries, and which its delete never removes.
DAEMON_MIRROR = "Test"


def _delete(client: TestClient, name: str) -> Response:
    resp: Response = client.delete(f"/api/preset/{name}")
    return resp


def test_deleting_a_station_answers_200_naming_it_and_the_station_is_gone(http_client: TestClient) -> None:
    store = app_manager(http_client).presetops.store
    store.save(STATION, XML)
    resp = _delete(http_client, STATION)
    assert (resp.status_code, resp.json(), store.exists(STATION)) == (200, {"deleted": STATION}, False)


@pytest.mark.parametrize(
    ("name", "status", "code"),
    [
        pytest.param("Nowhere", 404, "not_found", id="unknown"),
        pytest.param(".hidden", 422, "name_invalid", id="invalid"),
    ],
)
def test_a_name_that_names_no_station_is_refused_by_its_code(
    http_client: TestClient, name: str, status: int, code: str
) -> None:
    resp = _delete(http_client, name)
    assert (resp.status_code, resp.json()["code"]) == (status, code)


def test_a_daemon_that_does_not_remove_the_mirror_answers_a_failed_write_and_keeps_the_station(
    http_client: TestClient,
) -> None:
    store = app_manager(http_client).presetops.store
    store.save(DAEMON_MIRROR, XML)
    resp = _delete(http_client, DAEMON_MIRROR)
    assert (resp.status_code, resp.json()["code"], store.exists(DAEMON_MIRROR)) == (502, "daemon_write_failed", True)


def test_a_daemon_that_cannot_be_read_answers_a_failed_read_and_keeps_the_station(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    store = app_manager(http_client).presetops.store
    store.save(STATION, XML)
    http_daemon["_down"] = True
    resp = _delete(http_client, STATION)
    assert (resp.status_code, resp.json()["code"], store.exists(STATION)) == (502, "daemon_read_failed", True)
