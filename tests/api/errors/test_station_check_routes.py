"""``POST /api/station/checks/*``: the Station builder's five checks over REST.

What each check concludes is the business of ``tests/core/test_naa_bringup.py``, ``test_ipv6_check.py``,
``test_usb_listings.py``, ``test_connection_check.py`` and ``test_dsd48_check.py``. This file holds the routes'
answers: each runs and answers its result whether the engine is playing or stopped, and a daemon that fails or a
backend with no devices is refused by its code.

A scene runs the app over the fake 8088 daemon and a fake Control API daemon whose State says what is playing, posts to
each route once, and keeps the answers; the cases read them. Standing the app up and restarting the fake daemon cost
more function calls than one case may spend, so each scene is driven once for the module.
"""

import contextlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import fake_http
import pytest
from apps import connection_stands, wait_for_api
from conftest import spawn_threaded_daemon
from fixtures_clients import app

from hqptuner.core.checks import usbcheck

STOPPED = "0"
PLAYING = "2"
FIRST = "S26/hw:CARD=Output,DEV=0"
SECOND = "S30/hw:CARD=Other,DEV=0"

USB_BODY = {"backend": "network", "first": FIRST, "second": SECOND}
DEVICE_BODY = {"backend": "network", "device": SECOND}
#: What the fake daemon's announcement for the network device it restarts on carries, one line per format.
ANNOUNCED = ["44100/32/2 [pcm]", "192000/32/2 [pcm]", "2822400/1/2 [dsd]", "3072000/1/2 [dsd]"]
#: Each check's route, body and the answer it gives on the fake daemon, which lists both listings and keeps both.
CHECKS = {
    "refresh-devices": ("/api/station/checks/refresh-devices", {}, [{"value": v, "label": v} for v in (FIRST, SECOND)]),
    "ipv6": ("/api/station/checks/ipv6", {"naa": SECOND}, True),
    "usb-listings": ("/api/station/checks/usb-listings", USB_BODY, {"reason": usbcheck.NEITHER_GONE}),
    "connection": (
        "/api/station/checks/connection",
        DEVICE_BODY,
        {"device": SECOND, "pcm_rates": [44100, 192000], "dsd_rates": [2822400, 3072000]},
    ),
    "dsd48": ("/api/station/checks/dsd48", DEVICE_BODY, "yes"),
}
#: The backend that names no device, put to the USB route.
NO_LISTINGS = "no-listings"
#: The two device limit routes, each put a backend that names no device the check can write.
NOT_CHECKABLE = ["connection", "dsd48"]
NAMES = list(CHECKS)


@dataclass(frozen=True)
class Answered:
    """What a route answered: its status and its JSON body."""

    status: int
    body: Any


def announcing_daemon() -> dict[str, Any]:
    """A fake 8088 daemon on the ALSA backend that writes the announcement of the network device it restarts on."""
    daemon = fake_http.state()
    daemon["backend"] = "alsa"
    daemon["_adopts"] = {
        "backend": ("output", "type"),
        "_naa_address": ("network", "address"),
        "_naa_device": ("network", "device"),
    }

    def restarted() -> None:
        if "_naa_address" in daemon:
            daemon["net_device"] = f"{daemon['_naa_address']}/{daemon['_naa_device']}"
        if daemon["backend"] == "network":
            endpoint, _, name = daemon["net_device"].partition("/")
            daemon["_log"] += f"NAA output endpoint '{endpoint}' : '{name}'\n"
            daemon["_log"] += "".join(f"NAA output network format: {f}\n" for f in ANNOUNCED)

    daemon["_on_restore"] = restarted
    return daemon


def drive(root: Path, state: str, *, down: bool) -> dict[str, Answered]:
    """Post to each check's route once, and to the USB route with a backend that has no devices, with the Control API
    fake reporting ``state`` and, when ``down``, the 8088 fake refusing every request."""
    with contextlib.ExitStack() as stack:
        serving = fake_http.spawn(announcing_daemon())
        http = next(serving)
        stack.callback(next, serving, None)
        control = spawn_threaded_daemon({"state": state})
        stack.callback(next, control, None)
        clients = app(http, root, next(control), None)
        client = next(clients)
        stack.callback(next, clients, None)
        wait_for_api(client, connection_stands)
        http["_down"] = down
        posted = {name: client.post(path, json=body) for name, (path, body, _answer) in CHECKS.items()}
        posted[NO_LISTINGS] = client.post(CHECKS["usb-listings"][0], json={**USB_BODY, "backend": "combo"})
        for name in NOT_CHECKABLE:
            posted[f"{name}-not-checkable"] = client.post(CHECKS[name][0], json={**DEVICE_BODY, "backend": "combo"})
        return {name: Answered(resp.status_code, resp.json()) for name, resp in posted.items()}


@pytest.fixture(scope="module", params=[STOPPED, PLAYING], ids=["stopped", "playing"])
def scene(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Answered]:
    """Every route posted to, with the engine stopped or playing."""
    return drive(tmp_path_factory.mktemp("scene"), request.param, down=False)


@pytest.fixture(scope="module")
def down(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Answered]:
    """Every route posted to, with the 8088 daemon down."""
    return drive(tmp_path_factory.mktemp("down"), STOPPED, down=True)


@pytest.mark.parametrize("name", NAMES)
def test_each_check_runs_whatever_the_engine_is_doing_and_is_not_refused(scene: dict[str, Answered], name: str) -> None:
    assert scene[name].status == 200


@pytest.mark.parametrize("name", NAMES)
def test_each_check_answers_its_result_whatever_the_engine_is_doing(scene: dict[str, Answered], name: str) -> None:
    assert scene[name].body["answer"] == CHECKS[name][2]


def test_a_backend_with_no_device_listings_is_refused_as_invalid_input(scene: dict[str, Answered]) -> None:
    refused = scene[NO_LISTINGS]
    assert (refused.status, refused.body["code"]) == (422, "invalid_input")


@pytest.mark.parametrize("name", NOT_CHECKABLE)
def test_a_backend_with_no_device_to_write_is_refused_as_invalid_input(scene: dict[str, Answered], name: str) -> None:
    refused = scene[f"{name}-not-checkable"]
    assert (refused.status, refused.body["code"]) == (422, "invalid_input")


@pytest.mark.parametrize("name", NAMES)
def test_a_daemon_that_cannot_be_read_refuses_each_check_by_its_code(down: dict[str, Answered], name: str) -> None:
    refused = down[name]
    assert (refused.status, refused.body["code"]) == (502, "daemon_read_failed")
