"""The login route, over the wire against the fake 8088 daemon (docs/testing.md).

HQPTuner's own pair check is never replaced: every case logs in through ``POST /api/login`` and the fake daemon
answers the Digest request the check sends. Every record file lives under ``tmp_path``.
"""

import hashlib
import json
import re
from collections.abc import Callable, Iterator
from contextlib import ExitStack
from pathlib import Path
from typing import Any

import fake_http
import httpx
import pytest
from apps import cookie_of, ready_app, serve_app, settle_app
from fake_network import NETWORK
from fastapi.testclient import TestClient
from virtual_clock import VirtualClock

from hqptuner.api.factory import create_app
from hqptuner.api.gate import LOGIN_COOKIE
from hqptuner.config import Config
from hqptuner.core.connection import ConnectionRecord, ConnectionStore
from hqptuner.core.login import SAVED_LIFETIME

PAIR = {"username": "admin", "password": "pw"}
ALIAS = "127.0.0.2"

Serve = Callable[..., dict[str, Any]]
Build = Callable[..., TestClient]


@pytest.fixture
def store_path(tmp_path: Path) -> Path:
    return tmp_path / "connection.json"


@pytest.fixture
def serve() -> Iterator[Serve]:
    """Serve a fake 8088 daemon with the given state overrides; every one is taken down at teardown."""
    servers: list[Iterator[dict[str, Any]]] = []

    def start(host: str = "127.0.0.1", port: int = 0, **overrides: object) -> dict[str, Any]:
        server = fake_http.spawn(fake_http.state(**overrides), host=host, bind_port=port, in_process=True)
        servers.append(server)
        return next(server)

    yield start
    for server in servers:
        next(server, None)


@pytest.fixture
def build(tmp_path: Path, store_path: Path, threaded_daemon_port: int) -> Iterator[Build]:
    """Build the app with the pair admin/pw in force and its 8088 lane on ``port``, handed over ready; ``record`` is
    stored first. ``ready=False`` is for a case whose subject is a start that cannot reach ready, a record that leaves
    no password: both daemons answer and the app is handed over as it started."""
    with ExitStack() as stack:

        def make(port: int, *, record: ConnectionRecord | None = None, ready: bool = True) -> TestClient:
            if record is not None:
                ConnectionStore(store_path).write(record)
            cfg = Config(
                hqp_host="127.0.0.1",
                hqp_control_port=threaded_daemon_port,
                hqp_http_port=port,
                hqp_username="admin",
                hqp_password="pw",
                connection_file=store_path,
                backup_dir=tmp_path,
                preset_dir=tmp_path / "presets",
            )
            if ready:
                return stack.enter_context(ready_app(cfg))
            return stack.enter_context(serve_app(create_app(cfg, VirtualClock(), NETWORK)))

        yield make


def log_in(client: TestClient, *, remember: bool = False, **fields: object) -> httpx.Response:
    response: httpx.Response = client.post("/api/login", json={**PAIR, "remember": remember, **fields})
    return response


def username_of(header: str) -> str:
    """The username a Digest ``Authorization`` header names."""
    fields: dict[str, str] = dict(re.findall(r'(\w+)="?([^",]*)"?', header))
    return fields["username"]


def digest_built_from(header: str, password: str) -> bool:
    """Whether the Digest ``Authorization`` header was built from ``password``."""
    fields: dict[str, str] = dict(re.findall(r'(\w+)="?([^",]*)"?', header))

    def md5(text: str) -> str:
        return hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()

    ha1 = md5(f"{fields['username']}:{fields['realm']}:{password}")
    ha2 = md5(f"GET:{fields['uri']}")
    return fields["response"] == md5(f"{ha1}:{fields['nonce']}:{fields['nc']}:{fields['cnonce']}:{fields['qop']}:{ha2}")


def test_a_wrong_pair_is_refused_and_sets_no_cookie(serve: Serve, build: Build) -> None:
    daemon = serve()
    client = build(daemon["_port"])
    daemon["_refuse_auth"] = True
    response = log_in(client)
    assert (response.status_code, response.json()["code"], "set-cookie" in response.headers) == (
        401,
        "login_refused",
        False,
    )


def test_a_correct_pair_sets_a_cookie_scripts_cannot_read_and_other_sites_cannot_send(
    serve: Serve, build: Build
) -> None:
    morsel = cookie_of(log_in(build(serve()["_port"])))
    assert (morsel["httponly"], morsel["samesite"].lower(), morsel["path"], morsel["secure"]) == (
        True,
        "strict",
        "/",
        "",
    )


@pytest.mark.parametrize(
    ("remember", "max_age"),
    [(False, ""), (True, str(int(SAVED_LIFETIME.total_seconds())))],
    ids=["log-in-every-time-is-a-session-cookie", "save-password-lasts-the-login-lifetime"],
)
def test_the_cookie_lasts_as_long_as_the_choice_the_login_made(
    serve: Serve, build: Build, max_age: str, *, remember: bool
) -> None:
    morsel = cookie_of(log_in(build(serve()["_port"]), remember=remember))
    assert (morsel["max-age"], morsel["expires"]) == (max_age, "")


def test_a_daemon_that_does_not_answer_is_not_a_refusal_and_sets_no_cookie(serve: Serve, build: Build) -> None:
    daemon = serve()
    client = build(daemon["_port"])
    daemon["_take_lane_down"]()
    response = log_in(client)
    assert (response.status_code, response.json()["code"], "set-cookie" in response.headers) == (
        503,
        "login_not_answered",
        False,
    )


def test_a_blank_password_is_checked_as_blank_never_filled_from_the_pair_in_force(serve: Serve, build: Build) -> None:
    daemon = serve(_challenge_auth=True)
    log_in(build(daemon["_port"]), password="")
    header = daemon["_authorizations"][-1]["header"]
    assert [digest_built_from(header, ""), digest_built_from(header, "pw")] == [True, False]


def test_a_login_naming_another_host_is_checked_against_that_host(serve: Serve, build: Build) -> None:
    refusing = serve()
    serve(host=ALIAS, port=refusing["_port"])
    client = build(refusing["_port"], record=ConnectionRecord("127.0.0.1", "admin", "pw", remember=True))
    refusing["_refuse_auth"] = True
    assert log_in(client, host=ALIAS).status_code == 200


def test_an_accepted_login_naming_another_host_retargets_to_it(serve: Serve, build: Build) -> None:
    refusing = serve()
    serve(host=ALIAS, port=refusing["_port"])
    client = build(refusing["_port"], record=ConnectionRecord("127.0.0.1", "admin", "pw", remember=True))
    refusing["_refuse_auth"] = True
    log_in(client, host=ALIAS)
    assert client.get("/api/connection").json()["host"] == ALIAS


def test_an_accepted_login_with_a_new_pair_becomes_the_pair_in_force(serve: Serve, build: Build) -> None:
    client = build(serve()["_port"])
    log_in(client, username="other", password="new")
    assert client.get("/api/connection").json()["username"] == "other"


SAVED = ConnectionRecord("127.0.0.1", "admin", "pw", remember=True)
ASKED = ConnectionRecord("127.0.0.1", "admin", "", remember=False)
NEW_PAIR = {"username": "other", "password": "new"}


def test_a_log_in_every_time_login_with_the_pair_in_force_leaves_a_saved_record_as_it_was(
    serve: Serve, build: Build, store_path: Path
) -> None:
    client = build(serve()["_port"], record=SAVED)
    before = store_path.read_bytes()
    response = log_in(client, remember=False, password="pw")
    assert (response.status_code, store_path.read_bytes() == before) == (200, True)


def status_with(client: TestClient, token: str) -> int:
    """The status the app answers a client that sends ``token`` as its login cookie and nothing else."""
    bare = TestClient(client.app)
    return int(bare.get("/api/connection", headers={"Cookie": f"{LOGIN_COOKIE}={token}"}).status_code)


def restart(build: Build, port: int) -> TestClient:
    """Build a second app over the same record and login secret, handed over once its loops have settled."""
    restarted = build(port, ready=False)
    settle_app(restarted)
    return restarted


@pytest.mark.parametrize("stored", [None, ASKED], ids=["no-record", "ask-record"])
def test_a_save_password_login_with_a_new_pair_stays_logged_in_across_a_restart(
    serve: Serve, build: Build, stored: ConnectionRecord | None
) -> None:
    port = serve()["_port"]
    # a record that holds no password leaves the app without an 8088 client, so it cannot read ready
    client = build(port, record=stored, ready=stored is None)
    token = cookie_of(log_in(client, remember=True, **NEW_PAIR)).value
    assert status_with(restart(build, port), token) == 200


def test_a_save_password_login_with_a_new_pair_restarts_the_8088_lane_on_that_pair(serve: Serve, build: Build) -> None:
    log_in(build(serve()["_port"]), remember=True, **NEW_PAIR)
    # the first app keeps polling its own daemon, so the restart is served by a second one that hears it alone
    restarted = serve(_challenge_auth=True)
    restart(build, restarted["_port"])
    headers = [entry["header"] for entry in restarted["_authorizations"][-1:]]
    assert [(username_of(header), digest_built_from(header, NEW_PAIR["password"])) for header in headers] == [
        (NEW_PAIR["username"], True)
    ]


def test_a_save_password_login_with_a_new_pair_over_an_ask_every_time_record_stores_the_password(
    serve: Serve, build: Build, store_path: Path
) -> None:
    client = build(serve()["_port"], record=ASKED, ready=False)
    log_in(client, remember=True, **NEW_PAIR)
    assert ConnectionStore(store_path).read() == ConnectionRecord("127.0.0.1", "other", "new", remember=True)


def test_a_save_password_login_with_the_pair_a_log_in_every_time_login_put_in_force_stores_the_password(
    serve: Serve, build: Build, store_path: Path
) -> None:
    client = build(serve()["_port"])
    log_in(client, remember=False, **NEW_PAIR)
    log_in(client, remember=True, **NEW_PAIR)
    assert ConnectionStore(store_path).read() == ConnectionRecord("127.0.0.1", "other", "new", remember=True)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (NEW_PAIR, ConnectionRecord("127.0.0.1", "other", "", remember=False)),
        ({"host": ALIAS}, ConnectionRecord(ALIAS, "admin", "", remember=False)),
    ],
    ids=["new-pair", "new-host"],
)
@pytest.mark.parametrize("stored", [None, SAVED, ASKED], ids=["no-record", "save-record", "ask-record"])
def test_a_log_in_every_time_login_with_a_new_pair_or_host_stores_it_without_a_password(
    serve: Serve,
    build: Build,
    store_path: Path,
    stored: ConnectionRecord | None,
    change: dict[str, str],
    expected: ConnectionRecord,
) -> None:
    daemon = serve()
    serve(host=ALIAS, port=daemon["_port"])
    client = build(daemon["_port"], record=stored, ready=stored is not ASKED)
    log_in(client, remember=False, **change)
    assert ConnectionStore(store_path).read() == expected


def test_a_login_that_changes_nothing_writes_no_record(serve: Serve, build: Build, store_path: Path) -> None:
    response = log_in(build(serve()["_port"]), remember=True)
    assert (response.status_code, store_path.exists()) == (200, False)


PINS = {"host": "HQPTUNER_HQP_HOST", "username": "HQPTUNER_HQP_USERNAME", "password": "HQPTUNER_HQP_PASSWORD"}
PINNED_TO = {"host": "127.0.0.1", "username": "admin", "password": "pw"}
OTHER = {"host": ALIAS, "username": "other", "password": "new"}


def pin(monkeypatch: pytest.MonkeyPatch, **values: str) -> None:
    """Pin the named fields in the environment, as the Docker install does; the rest are unset."""
    for field, name in PINS.items():
        monkeypatch.delenv(name, raising=False)
        if field in values:
            monkeypatch.setenv(name, values[field])


@pytest.mark.parametrize("field", ["username", "password"])
def test_a_login_naming_a_value_the_environment_pins_differently_is_forbidden_before_anything_is_sent_or_written(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build, store_path: Path, field: str
) -> None:
    pin(monkeypatch, **PINNED_TO)
    daemon = serve()
    serve(host=ALIAS, port=daemon["_port"])
    client = build(daemon["_port"])
    sent = daemon["_requests"]
    response = client.post("/api/login", json={**PAIR, field: OTHER[field]})
    assert (
        response.status_code,
        response.json()["code"],
        "set-cookie" in response.headers,
        store_path.exists(),
        daemon["_requests"] - sent,
    ) == (403, "login_values_pinned", False, False, 0)


def test_a_login_naming_exactly_the_pinned_values_logs_in(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build
) -> None:
    pin(monkeypatch, **PINNED_TO)
    response = log_in(build(serve()["_port"]), host=PINNED_TO["host"])
    assert (response.status_code, "set-cookie" in response.headers) == (200, True)


def test_a_login_naming_no_host_under_a_pinned_host_uses_the_pinned_host(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build
) -> None:
    pin(monkeypatch, **PINNED_TO)
    assert log_in(build(serve()["_port"])).status_code == 200


def test_a_login_naming_another_host_under_a_pinned_host_is_checked_at_the_pinned_host_and_answered_with_a_cookie(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build
) -> None:
    pin(monkeypatch, host=PINNED_TO["host"])
    daemon = serve()
    named = serve(host=ALIAS, port=daemon["_port"])
    client = build(daemon["_port"])
    named["_refuse_auth"] = True
    response = log_in(client, host=ALIAS)
    assert (response.status_code, "set-cookie" in response.headers) == (200, True)


def test_a_login_naming_another_host_under_a_pinned_host_stays_connected_to_the_pinned_host(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build
) -> None:
    pin(monkeypatch, host=PINNED_TO["host"])
    daemon = serve()
    serve(host=ALIAS, port=daemon["_port"])
    client = build(daemon["_port"])
    response = log_in(client, host=ALIAS)
    assert (response.status_code, client.get("/api/connection").json().get("host")) == (200, PINNED_TO["host"])


def test_a_login_may_change_every_field_the_environment_does_not_pin(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build
) -> None:
    pin(monkeypatch, password="pw")
    client = build(serve()["_port"])
    log_in(client, username="other", password="pw")
    assert client.get("/api/connection").json()["username"] == "other"


def test_an_empty_pin_is_no_pin(monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build) -> None:
    pin(monkeypatch, host="", username="", password="")
    refusing = serve()
    serve(host=ALIAS, port=refusing["_port"])
    client = build(refusing["_port"])
    refusing["_refuse_auth"] = True
    assert log_in(client, host=ALIAS).status_code == 200


def test_a_save_password_login_under_a_pinned_password_writes_no_pinned_value_to_the_record(
    monkeypatch: pytest.MonkeyPatch, serve: Serve, build: Build, store_path: Path
) -> None:
    pin(monkeypatch, password=PINNED_TO["password"])
    client = build(serve()["_port"], record=ASKED)
    log_in(client, remember=True)
    assert json.loads(store_path.read_text())["password"] != PINNED_TO["password"]


def test_a_save_password_login_whose_record_cannot_be_written_is_refused_with_no_cookie(
    serve: Serve, build: Build, store_path: Path
) -> None:
    client = build(serve()["_port"], record=ASKED, ready=False)
    # a directory the process may write into but not list: a record write cannot flush it to disk and fails, while
    # the login secret's write, which never lists it, goes through
    store_path.parent.chmod(0o300)
    try:
        response = log_in(client, remember=True, password="")
    finally:
        store_path.parent.chmod(0o700)
    assert (response.status_code, response.json().get("code"), "set-cookie" in response.headers) == (
        500,
        "store_unwritable",
        False,
    )
