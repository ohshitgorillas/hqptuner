"""Connection REST surface — where the daemon is and who HQPTuner is to it, set while HQPTuner runs.

Two routes over the install-owned record in ``core/connection``. The write route is the only path that moves a
credential without a restart: it saves the record, moves the three fields into the live config, installs the 8088
client the new pair earns, and takes the control lane down so it comes back on the new address.

The password goes in and never comes back out. The read route answers whether one is held, not what it is: this
surface is reachable by any browser that reaches HQPTuner's own port, and a credential that is written once has no
reason to be readable afterwards (architecture section 3 keeps credentials server-side).
"""

import contextlib
from dataclasses import dataclass

import httpx
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from hqptuner.api.deps import Mgr, config_of
from hqptuner.api.errors import ErrorBody, refuse
from hqptuner.api.gate import login_of, set_login_cookie
from hqptuner.conf.httpauth import InvalidHostError, check_host
from hqptuner.config import Config
from hqptuner.core.connection import (
    ConnectionRecord,
    ConnectionStore,
    PinnedMismatch,
    build_http_client,
    held_record,
    layer_onto_config,
    pinned_mismatch,
    stored_form,
)
from hqptuner.core.login import LoginSecret, mint
from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes.http.forms import FormsOutcome

router = APIRouter(prefix="/api")


class ConnectionBody(BaseModel):
    """One saved connection for ``POST /api/connection``.

    Every field is optional and defaults to what HQPTuner is using now, so a client keeping the host need not send the
    password back: a blank or absent password keeps the stored one. A save that changes the host must carry a
    non-empty username and password, because the stored pair is never sent to a host the user did not choose with it.
    ``remember`` false saves the host and the username and stores no password, which is the
    "log in every time" the user asked for: the pair lives in this process until it stops. Omitting ``remember``
    keeps the choice the stored record holds, and an install that has never made one is not asked to store anything.
    """

    host: str | None = None
    username: str | None = None
    password: str | None = None
    remember: bool | None = None


class HostInvalidError(ErrorBody):
    """The host a save or a login names is not a hostname, an IPv4 literal or a bare IPv6 literal."""

    code = "host_invalid"

    def __init__(self) -> None:
        """Render the fixed, owner-approved wording; this template carries no interpolated fact."""
        super().__init__(
            "The host address was invalid; enter an IP address or hostname only without ports, paths, or spaces."
        )


class LoginValuesPinnedError(ErrorBody):
    """A login's username or password, or a save's host, username or password, is not the one the environment pins."""

    code = "login_values_pinned"

    def __init__(self, mismatch: PinnedMismatch) -> None:
        """Render the owner-approved wording for the group of pinned values the request named differently."""
        super().__init__(_PINNED_SENTENCES[mismatch])


_PINNED_SENTENCES = {
    PinnedMismatch.ADDRESS: "The address was hard-coded when HQPTuner started, so it can't be changed here.",
    PinnedMismatch.CREDENTIALS: (
        "The username and password were hard-coded when HQPTuner started, so they can't be changed here."
    ),
    PinnedMismatch.ALL: (
        "The address, username, and password were hard-coded when HQPTuner started, so they can't be changed here."
    ),
}


def refuse_pinned(host: str, username: str, password: str) -> None:
    """Refuse with ``login_values_pinned`` when any value differs from the one the environment pins."""
    mismatch = pinned_mismatch(host, username, password)
    if mismatch is not PinnedMismatch.NONE:
        raise refuse(LoginValuesPinnedError(mismatch))


class CredentialsRequiredError(ErrorBody):
    """A save moves the connection to another host without carrying both a username and a password."""

    code = "credentials_required"

    def __init__(self) -> None:
        """Render the fixed, owner-approved wording; this template carries no interpolated fact."""
        super().__init__(
            "HQPTuner requires a new username and password when switching host addresses for security; "
            "please re-enter your credentials."
        )


def checked_host(host: str) -> str:
    """Return ``host`` when it is a valid daemon host; refuse with ``host_invalid`` before anything is saved or sent."""
    try:
        return check_host(host)
    except InvalidHostError:
        raise refuse(HostInvalidError()) from None


def store_of(request: Request) -> ConnectionStore:
    """Return the app's connection store."""
    store: ConnectionStore = request.app.state.connections
    return store


@dataclass(frozen=True)
class ConnectionReport:
    """``GET /api/connection``: where we dial, who we are, and whether a password is held."""

    host: str
    username: str
    remember: bool
    has_password: bool


@dataclass(frozen=True)
class ConnectionWriteReport(ConnectionReport):
    """``POST /api/connection``: the connection as saved, plus the refresh's own answer."""

    lane: FormsOutcome


def connection_report(cfg: Config, *, remembered: bool) -> ConnectionReport:
    """Return the connection as a client may see it: where we dial, who we are, and whether a password is held.

    ``has_password`` is whether one was CHOSEN, not whether the field is filled: the field carries hqplayerd's
    published default until somebody replaces it, and reporting that as a held password tells a fresh install it
    holds a credential nobody typed.
    """
    return ConnectionReport(
        host=cfg.hqp_host,
        username=cfg.hqp_username,
        remember=remembered,
        has_password=cfg.hqp_password_chosen,
    )


def remembered(store: ConnectionStore) -> bool:
    """Whether the stored record keeps the password; nothing saved yet reads as no.

    The record is the install's, and the latest choice to write it decides: a Connection-panel save, or a login whose
    own choice it carries. A "save password" login stores the password for the install, and a "log in every time"
    login with the pair in force never changes the record, so one device's choice never clears a password another
    saved. No is the default because storing a password is the choice with the consequence, and an install holding no
    record has not asked for it. A record the store refuses, corrupt or naming an invalid host, is no choice made
    and reads as no: the login that follows a start without it must not fail on the file the save that replaces it
    is meant to fix.
    """
    record = held_record(store)
    return False if record is None else record.remember


async def apply_connection(
    cfg: Config,
    store: ConnectionStore,
    manager: ConnectionManager,
    record: ConnectionRecord,
    *,
    password_carried: bool = True,
) -> FormsOutcome:
    """Save ``record`` and move HQPTuner onto it without a restart; answer what the 8088 refresh said.

    Shared by the Connection panel's save and by a login that brings a pair or host other than the one in force.
    ``password_carried`` is whether the request itself brought the password in ``record``: when it did not, the file
    keeps the password it held and the in-memory one lives for this run only. The file never takes a pinned field.
    """
    store.write(stored_form(record, held_record(store), password_carried=password_carried))
    # The request's record, not the stored one: `remember` false stores no password, and the pair is meant to work
    # for the rest of this run — "log in every time" is every HQPTuner restart, not every request.
    layer_onto_config(cfg, record)
    manager.http_client = build_http_client(cfg, manager.network, manager.clock)
    await manager.retarget()
    lane = FormsOutcome.NO_CREDENTIALS
    if manager.http_client is not None:
        # Fill the 8088 snapshots the new pair just unlocked, here rather than at the next poll: the user typed a
        # credential to make the configuration surface work, and a route that keeps answering 503 for a poll interval
        # afterwards reads as the credential having been refused.
        #
        # The refresh's own answer, not `readings.credentials_ok`: that field is written only on a refusal, so it
        # still holds the previous pair's verdict when this attempt failed on the wire, and a browser reading it
        # would report a rejection of a pair the daemon never saw. `lane` starts at the silence a capability read
        # that raises into the suppression leaves behind, which is the truthful reading of a half-finished refresh.
        lane = FormsOutcome.NO_ANSWER
        with contextlib.suppress(httpx.HTTPError, OSError, TimeoutError):
            lane = await manager.refresh_http_forms()
    manager.audit.connection_set(cfg.hqp_host, cfg.hqp_username, remember=record.remember)
    return lane


def record_from(body: ConnectionBody, cfg: Config, store: ConnectionStore) -> ConnectionRecord:
    """Return the record ``body`` asks to save, or raise the refusal that keeps it from being saved.

    Every field the body omits is the one in force. Nothing is written or sent here: a refusal leaves the live
    config, the stored record and every daemon as they were.
    """
    held = held_record(store)
    host = checked_host(body.host if body.host is not None else cfg.hqp_host)
    username = body.username if body.username is not None else cfg.hqp_username
    password = body.password if body.password is not None else cfg.hqp_password
    # A value the environment pins to something else is not this surface's to change, and an omitted field is the one
    # in force, which a pin already holds.
    refuse_pinned(host, username, password)
    if host != cfg.hqp_host and not (body.username and body.password):
        raise refuse(CredentialsRequiredError())
    return ConnectionRecord(
        host=host,
        username=username,
        password=password,
        # Silence about the choice is not a request to change it: a client correcting the address alone
        # would otherwise flip an install that asked to be asked every time into one that stores the pair.
        remember=body.remember if body.remember is not None else bool(held and held.remember),
    )


@router.get("/connection")
def read_connection(request: Request) -> ConnectionReport:
    """Answer with the daemon address and username in force, and whether a password is held.

    Never the password itself: this surface is reachable by anything that reaches HQPTuner's own port.
    """
    return connection_report(config_of(request), remembered=remembered(store_of(request)))


@router.post("/connection")
async def write_connection(
    body: ConnectionBody, request: Request, response: Response, manager: Mgr
) -> ConnectionWriteReport:
    """Save the connection, then move HQPTuner onto it without a restart.

    The record is saved whatever the daemon says: verifying first would mean refusing to record a host the user is
    about to switch on, and a credential that cannot be saved while the daemon is down is a credential the user
    cannot fix an outage with.
    """
    cfg = config_of(request)
    store = store_of(request)
    login = login_of(request)
    pair_before = (cfg.hqp_username, cfg.hqp_password)
    record = record_from(body, cfg, store)
    lane = await apply_connection(cfg, store, manager, record, password_carried=body.password is not None)
    if login is not None and (cfg.hqp_username, cfg.hqp_password) != pair_before:
        # A login is bound to the pair, so this save ends every login made under the old one, this browser's
        # included. This browser's is replaced under the new pair, keeping its kind and issue time: a save
        # never extends a login, and the save's `remember` is the install's record choice, not this login's.
        secret: LoginSecret = request.app.state.login_secret
        token = mint(secret, cfg.hqp_username, cfg.hqp_password, login.kind, login.issued)
        set_login_cookie(response, token, login.kind)
    answer = connection_report(cfg, remembered=record.remember)
    return ConnectionWriteReport(
        host=answer.host,
        username=answer.username,
        remember=answer.remember,
        has_password=answer.has_password,
        lane=lane,
    )
