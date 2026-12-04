"""Where the daemon is and who we are to it, settable at runtime and kept for the install.

``config.py`` reads ``hqp_host``, ``hqp_username`` and ``hqp_password`` from ``HQPTUNER_*`` at construction only; that
is fine on the container, where an operator writes a compose file, and useless on a Windows install, where nobody
sets an environment variable and there is no place to type a credential.

The store holds one record — host, username, password, ``remember`` — written whole on every save. ``remember`` false
still writes a record: the host and the username belong to the install either way, and the password is written as the
empty string, which is how "log in every time" survives a restart without leaving the password on disk.

Layering, in order, per start:

1. a non-empty ``HQPTUNER_HQP_HOST`` / ``_USERNAME`` / ``_PASSWORD`` wins, so a container's pins keep their meaning
2. otherwise a stored record is the whole answer for all three fields, never field by field: an omitted password
   falling back to the stock pair at ``config.py`` would hand a configured install a credential it never chose
3. otherwise the defaults in ``config.py`` stand, which is a fresh install with nothing configured

The record on disk is what the user chose to store, never what the environment dictated or what only lives in memory.
A field the environment pins is written as the value the file already held for it, or as the field's default when the
file held none (the password: empty), so the file always reads as a whole record and takes the pin's place once the pin
is removed. The password is written only when the request carried one or the file already held one; a pair typed for
this run alone stays in the live config and is not copied to disk. A file that cannot be read as a record, or that
names an invalid host, holds nothing: a save replaces it.

An empty variable counts as absent, on the reading ``_optional_path`` already takes in ``config.py``: an empty value
is not a value, it is the absence of one.
"""

from __future__ import annotations

import contextlib
import enum
import json
import os
import threading
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from hqptuner import atomicwrite
from hqptuner.conf.httpauth import check_host
from hqptuner.conf.httpconf import HttpConfigClient
from hqptuner.config import CONNECTION_STORE, DEFAULT_HQP_HOST, DEFAULT_HQP_USERNAME
from hqptuner.core.network import Network
from hqptuner.presets.store.jsonfile import StoreCorruptError
from hqptuner.unwritable import reading, saving

if TYPE_CHECKING:
    from pathlib import Path

    from hqptuner.config import Config
    from hqptuner.core.clock import Clock

# The record's on-disk layout version — what the file MEANS, not which HQPTuner wrote it. Stamped on every write so a
# later layout can tell the shapes apart.
SCHEMA = 1

# The three fields this store layers under, each named by the variable that outranks it.
_ENV_HOST = "HQPTUNER_HQP_HOST"
_ENV_USERNAME = "HQPTUNER_HQP_USERNAME"
_ENV_CREDENTIAL = "HQPTUNER_HQP_PASSWORD"


class ConnectionStoreCorruptError(StoreCorruptError):
    """The connection record exists but cannot be read as one, naming this store as ``"connection"``."""

    def __init__(self, path: Path) -> None:
        """Render ``StoreCorruptError``'s wording for the connection store at ``path``."""
        super().__init__("connection", path)


@dataclass(frozen=True)
class ConnectionRecord:
    """One install's daemon address and management credentials, as they were last saved.

    ``password`` is the empty string whenever ``remember`` is false — the record is written whole, so there is no
    state in which a stale password survives the user turning remembering off.
    """

    host: str
    username: str
    password: str
    remember: bool


class ConnectionStore:
    """The connection record in one JSON file, created lazily on the first save."""

    def __init__(self, path: Path) -> None:
        """Bind the store to the JSON file at ``path``, which is not touched until the first write."""
        self._path = path
        self._lock = threading.Lock()

    def read(self) -> ConnectionRecord | None:
        """Return the stored record, or None when nothing has been saved.

        Raises ``StoreCorruptError`` when the file exists but cannot be read as a connection record, or names a host
        that is not a daemon address: a saved connection is a host and credentials the user typed, and losing that
        quietly would strand them on the wrong daemon with no card saying why. A host the 8088 client cannot build a
        URL from is as unreadable as a file that does not parse, and is handled the same way. Raises
        ``StoreUnwritableError`` when the filesystem refuses the read.
        """
        if not self._path.is_file():
            return None
        with reading(CONNECTION_STORE.what, self._path):
            text = self._path.read_text(encoding="utf-8")
        try:
            data = json.loads(text)
            return ConnectionRecord(
                host=check_host(str(data["host"])),
                username=str(data["username"]),
                password=str(data.get("password", "")),
                remember=bool(data.get("remember")),
            )
        except (ValueError, TypeError, KeyError) as exc:
            raise ConnectionStoreCorruptError(self._path) from exc

    def write(self, record: ConnectionRecord) -> None:
        """Replace the record with ``record``, whole.

        ``remember`` false writes the password as the empty string rather than leaving the field out: a reader that
        found no password would have to fall back somewhere, and the only honest fallback is "no password".
        """
        payload: dict[str, Any] = {
            "schema": SCHEMA,
            "host": record.host,
            "username": record.username,
            "password": record.password if record.remember else "",
            "remember": record.remember,
        }
        text = json.dumps(payload, indent=2) + "\n"
        with self._lock, saving(CONNECTION_STORE.what, self._path):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            # Mode 0600 is the protection on POSIX; on Windows ``os.open``'s mode sets only the read-only bit, so there
            # the per-user data directory's ACL is the protection.
            atomicwrite.write(self._path, text.encode("utf-8"), mode=0o600)


def _pinned(name: str) -> bool:
    """Report whether the environment pins this field, an empty value counting as absent."""
    return bool(os.environ.get(name, "").strip())


def pinned_host() -> str | None:
    """Return the host address the environment pins, or None when it pins none, an empty value counting as none."""
    return os.environ[_ENV_HOST] if _pinned(_ENV_HOST) else None


class PinnedMismatch(enum.Enum):
    """Which group of pinned values a login or save names differently: none, the address, the credentials, or all."""

    NONE = "none"
    ADDRESS = "address"
    CREDENTIALS = "credentials"
    ALL = "all"


def _differs(name: str, value: str) -> bool:
    return _pinned(name) and os.environ[name] != value


def pinned_mismatch(host: str, username: str, password: str) -> PinnedMismatch:
    """Report which group of the three values differs from the one the environment pins.

    The host is the address; a username or a password that differs is the credentials. A field the environment leaves
    unpinned, an empty value counting as unpinned, never differs.
    """
    address = _differs(_ENV_HOST, host)
    credentials = _differs(_ENV_USERNAME, username) or _differs(_ENV_CREDENTIAL, password)
    if address and credentials:
        return PinnedMismatch.ALL
    if address:
        return PinnedMismatch.ADDRESS
    if credentials:
        return PinnedMismatch.CREDENTIALS
    return PinnedMismatch.NONE


def held_record(store: ConnectionStore) -> ConnectionRecord | None:
    """Return the record the file holds, or None when it holds nothing usable.

    Nothing saved, a file that does not read as a record and a record whose host fails the host rule (``read``
    refuses it) all hold no record and no password: the next save replaces the file, which is what lets a user
    recover from a corrupt one.
    """
    record: ConnectionRecord | None = None
    with contextlib.suppress(StoreCorruptError):
        record = store.read()
    return record


def stored_form(record: ConnectionRecord, held: ConnectionRecord | None, *, password_carried: bool) -> ConnectionRecord:
    """Return what ``record`` is written to disk as, given the record the file holds.

    A pinned field takes the file's own value, or its default when the file held none, never the pinned value. The
    password is ``record``'s when the request carried one and it is not pinned, otherwise the file's own, otherwise
    empty. The live config keeps ``record`` itself: this binds the file only.
    """
    host = held.host if held else DEFAULT_HQP_HOST
    username = held.username if held else DEFAULT_HQP_USERNAME
    password = held.password if held else ""
    carried = password_carried and not _pinned(_ENV_CREDENTIAL)
    return ConnectionRecord(
        host=host if _pinned(_ENV_HOST) else record.host,
        username=username if _pinned(_ENV_USERNAME) else record.username,
        password=record.password if carried else password,
        remember=record.remember,
    )


def host_is_unchosen(record: ConnectionRecord | None) -> bool:
    """Report whether nothing has named the daemon's host: no saved record, and no variable pinning it.

    The one state in which HQPTuner is free to look for a daemon itself. Anything the user or the deployment
    named outranks what a search would find, which is the same order ``layer_onto_config`` keeps.
    """
    return record is None and not _pinned(_ENV_HOST)


def layer_onto_config(cfg: Config, record: ConnectionRecord | None) -> None:
    """Move the stored host and credentials into ``cfg``, leaving every field the environment pins alone.

    Mutates the config in place because it is the object every lane already holds: the control lane re-reads
    ``cfg.hqp_host`` on each reconnect (``core/loader``), so a new address needs no wiring beyond this.
    """
    if record is None:
        return
    if not _pinned(_ENV_HOST):
        cfg.hqp_host = record.host
    if not _pinned(_ENV_USERNAME):
        cfg.hqp_username = record.username
    if not _pinned(_ENV_CREDENTIAL):
        cfg.hqp_password = record.password


def build_http_client(cfg: Config, network: Network | None, clock: Clock | None = None) -> HttpConfigClient | None:
    """Build the 8088 configuration client for ``cfg`` on ``network``, or None when either credential is missing.

    Its exchanges end at their total deadline on ``clock``.

    One builder for both paths — app construction and a runtime save — so the rule "no credentials, no 8088 lane"
    (architecture section 3) is stated once.
    """
    if not cfg.hqp_username or not cfg.hqp_password:
        return None
    options = (network or Network()).http_options(cfg.hqp_host, cfg.hqp_http_port, clock)
    return HttpConfigClient(cfg.hqp_host, cfg.hqp_http_port, cfg.hqp_username, cfg.hqp_password, options)
