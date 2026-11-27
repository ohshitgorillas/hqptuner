"""``DELETE`` and ``PUT /api/preset/{name}``: deleting and saving a station over REST.

What a delete removes is ``tests/presets/test_station_delete.py``'s, and what a save writes is
``tests/core/test_station_save.py``'s. This file holds the routes' answers: the station deleted or saved and named,
whether a save restarted the engine, a name nobody holds, a name the rule refuses, and a daemon that fails.
"""

from typing import Any

import fake_http
import pytest
from apps import app_manager
from fake_config_xml import cfg_xml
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


NEW = "Day"
ANSWERS = {"title": "Kitchen"}


def _save(client: TestClient, name: str, body: dict[str, Any]) -> Response:
    resp: Response = client.put(f"/api/preset/{name}", json=body)
    return resp


def test_saving_a_new_station_answers_the_saved_name_and_that_the_engine_did_not_restart(
    http_client: TestClient,
) -> None:
    resp = _save(http_client, NEW, {"answers": ANSWERS})
    assert (resp.status_code, resp.json(), app_manager(http_client).presetops.store.exists(NEW)) == (
        200,
        {"name": NEW, "restarted": False},
        True,
    )


def test_saving_a_station_with_changed_hardware_answers_that_the_engine_restarted(http_client: TestClient) -> None:
    store = app_manager(http_client).presetops.store
    store.save(STATION, cfg_xml(fake_http.state()))
    resp = _save(http_client, STATION, {"source": STATION, "hardware": {"cuda": "convolution"}})
    assert (resp.status_code, resp.json()) == (200, {"name": STATION, "restarted": True})


@pytest.mark.parametrize(
    ("name", "body", "status", "code"),
    [
        pytest.param(".hidden", {}, 422, "name_invalid", id="name"),
        pytest.param(NEW, {"answers": {"no_such_field": "1"}}, 422, "invalid_input", id="answer"),
        pytest.param(NEW, {"hardware": {"cuda": "7"}}, 422, "invalid_input", id="override"),
        pytest.param(NEW, {"source": "Nowhere"}, 404, "not_found", id="source"),
    ],
)
def test_a_save_that_cannot_proceed_is_refused_by_its_code_and_stores_nothing(
    http_client: TestClient, name: str, body: dict[str, Any], status: int, code: str
) -> None:
    resp = _save(http_client, name, body)
    assert (resp.status_code, resp.json()["code"], app_manager(http_client).presetops.store.names()) == (
        status,
        code,
        [],
    )


def test_a_daemon_that_cannot_be_read_refuses_a_new_station_save_and_stores_nothing(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    http_daemon["_down"] = True
    resp = _save(http_client, NEW, {"answers": ANSWERS})
    assert (resp.status_code, resp.json()["code"], app_manager(http_client).presetops.store.names()) == (
        502,
        "daemon_read_failed",
        [],
    )
