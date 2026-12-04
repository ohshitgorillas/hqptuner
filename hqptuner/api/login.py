"""The login: a browser proves it knows the HQPlayer management pair, and gets a cookie that says so.

The typed pair is checked against hqplayerd itself, at the host the login names or the host in force. Nothing is
filled from the pair HQPTuner holds: a blank password is checked as blank. ``remember`` decides the cookie this
browser gets and the connection record the login writes: a "save password" login stores the password for the install,
and a "log in every time" login with the pair in force never changes the record.
"""

import enum
from dataclasses import dataclass

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from hqptuner.api.deps import Mgr, config_of
from hqptuner.api.errors import ErrorBody, refuse
from hqptuner.api.gate import set_login_cookie
from hqptuner.api.routes.connection import (
    ConnectionReport,
    apply_connection,
    checked_host,
    connection_report,
    refuse_pinned,
    remembered,
    store_of,
)
from hqptuner.conf.httpauth import PairVerdict, check_pair
from hqptuner.config import Config
from hqptuner.core.connection import ConnectionRecord, ConnectionStore, held_record, pinned_host, stored_form
from hqptuner.core.login import LoginKind, LoginSecret, mint
from hqptuner.core.manager import ConnectionManager

router = APIRouter(prefix="/api")


class LoginBody(BaseModel):
    """One login for ``POST /api/login``.

    ``remember`` true is the "save password" choice: the cookie outlasts the browser session. An omitted username or
    password is blank, never the one HQPTuner holds. ``host`` names the daemon to check against; omitted, the host in
    force. Under a host the environment pins, the login checks against the pinned host whatever ``host`` names.
    """

    username: str = ""
    password: str = ""
    remember: bool = False
    host: str | None = None


class LoginRefusedError(ErrorBody):
    """hqplayerd refused the typed username and password."""

    code = "login_refused"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("HQPlayer refused that username and password.")


class LoginNotAnsweredError(ErrorBody):
    """hqplayerd did not answer the check, so the pair is neither accepted nor refused."""

    code = "login_not_answered"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("HQPlayer did not answer.")


def secret_of(request: Request) -> LoginSecret:
    """Return the app's login secret."""
    secret: LoginSecret = request.app.state.login_secret
    return secret


def _login_host(body: LoginBody, cfg: Config) -> str:
    """Return the host a login checks its pair against and connects to.

    Under a host the environment pins, the host in force, which a pin holds, whatever ``body`` names. Otherwise the
    host ``body`` names, or the host in force when it names none, refused with ``host_invalid`` when it is not a daemon
    address.
    """
    if pinned_host() is not None:
        return cfg.hqp_host
    return checked_host((body.host or "").strip() or cfg.hqp_host)


def _differs(cfg: Config, host: str, username: str, password: str) -> bool:
    """Whether the typed pair and host are not the ones in force."""
    return (host, username, password) != (cfg.hqp_host, cfg.hqp_username, cfg.hqp_password)


class RecordWrite(enum.Enum):
    """How a login writes the connection record: not at all, as a Connection-panel save, or to the store alone."""

    NOTHING = "nothing"
    APPLY = "apply"
    STORE = "store"


@dataclass(frozen=True)
class LoginWrite:
    """The record a login writes, and how; ``record`` is None exactly when ``write`` is ``NOTHING``."""

    write: RecordWrite
    record: ConnectionRecord | None = None


def login_write(body: LoginBody, host: str, cfg: Config, held: ConnectionRecord | None) -> LoginWrite:
    """Decide what an accepted login at ``host`` writes to the connection record, given the record the file holds.

    A host or pair other than the one in force is applied as a Connection-panel save, with this login's own
    ``remember``. A "save password" login with the host and pair in force stores the typed password when a record is
    held and its stored form differs; nothing in force changes, so the store alone is written. Any other login writes
    nothing: a "log in every time" login with the pair in force never changes the record, and a login with the pair in
    force and no record writes no file.
    """
    typed = ConnectionRecord(host, body.username, body.password, body.remember)
    if _differs(cfg, host, body.username, body.password):
        return LoginWrite(RecordWrite.APPLY, typed)
    if body.remember and held is not None:
        stored = stored_form(typed, held, password_carried=True)
        if stored != held:
            return LoginWrite(RecordWrite.STORE, stored)
    return LoginWrite(RecordWrite.NOTHING)


async def _write_record(decision: LoginWrite, cfg: Config, store: ConnectionStore, manager: ConnectionManager) -> None:
    """Carry out ``decision``: apply its record as a Connection-panel save does, write it to the store, or nothing."""
    match decision:
        case LoginWrite(write=RecordWrite.APPLY, record=ConnectionRecord() as record):
            await apply_connection(cfg, store, manager, record)
        case LoginWrite(write=RecordWrite.STORE, record=ConnectionRecord() as record):
            store.write(record)


@router.post("/login")
async def login(body: LoginBody, request: Request, response: Response, manager: Mgr) -> ConnectionReport:
    """Check the typed pair against hqplayerd and answer with a login cookie, or refuse with no cookie.

    Under a host the environment pins, the login uses the pinned host whatever host it names. With no host pinned, a
    host that is not a daemon address is refused with ``host_invalid`` before anything else. A username or password
    that the environment pins to another value is refused before anything is sent or written: the cookie is bound to
    the pair in force, which a pin keeps out of the login's reach.

    An accepted login writes the record by its own ``remember`` choice. A pair or host that is not the one in force is
    applied as a Connection-panel save applies it. A "save password" login stores the password for the install, and
    a "log in every time" login with the pair in force never changes the record. The record is written before the
    secret is kept and the cookie minted, so a record the store cannot write sets no cookie.
    """
    cfg = config_of(request)
    store = store_of(request)
    host = _login_host(body, cfg)
    refuse_pinned(host, body.username, body.password)
    transport = manager.network.http_transport(host, cfg.hqp_http_port)
    verdict = await check_pair(
        host,
        cfg.hqp_http_port,
        body.username,
        body.password,
        cfg.request_timeout,
        transport=transport,
        deadline=manager.clock,
    )
    if verdict is PairVerdict.REFUSED:
        raise refuse(LoginRefusedError())
    if verdict is PairVerdict.NOT_ANSWERED:
        raise refuse(LoginNotAnsweredError())
    await _write_record(login_write(body, host, cfg, held_record(store)), cfg, store, manager)
    kind = LoginKind.SAVED if body.remember else LoginKind.SESSION
    secret = secret_of(request)
    if kind is LoginKind.SAVED:
        secret.persist()
    issued = manager.clock.now()
    set_login_cookie(response, mint(secret, cfg.hqp_username, cfg.hqp_password, kind, issued), kind)
    return connection_report(cfg, remembered=remembered(store))
