"""Append-only event log — what HQPTuner wrote, and what it was handed.

Every durable write in this application funnels through a handful of seams: the
staged-edit buffer, the apply that drains it, the ``<matrix_profile>`` writer,
and the preset store. None of them recorded anything on the success path, so a
write that landed on the wrong name left no trace of the payload that produced
it — the buffer that held it is cleared by the same request that applied it.

This module is that trace. It is off unless ``HQPTUNER_DEBUG_LOG`` names a path;
disabled, every emitter is a no-op and no file is created. Records are JSON
Lines so an incident is answerable with ``jq`` and nothing else, and the
emitters are typed per event rather than free-form so the vocabulary stays
readable a year from now.

Values are captured whole up to ``MAX_VALUE_BYTES`` — a 16-row pipeline set is
about 15 KB, so the payload behind a bad profile save is recoverable FROM the
log rather than merely described by it. Anything larger is truncated and its
full digest recorded, which keeps one pathological upload from filling the disk.
"""

from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, TypeGuard

from hqptuner import audit_narrow, audit_types
from hqptuner.clock import utc_now
from hqptuner.unwritable import reading, saving

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import datetime
    from pathlib import Path

log = logging.getLogger(__name__)

#: Per-value ceiling. Above this a value is truncated and digested instead.
MAX_VALUE_BYTES = 131_072

#: Roll the file once it passes this. Two files at this size is the worst case.
DEFAULT_MAX_BYTES = 16_000_000

#: What a refused read or write says it was handling.
WHAT = "the audit log"

#: Field names whose value never reaches the log, at any depth.
_REDACT_KEYS = frozenset({"password", "secret", "token"})
_REDACTED = "***"


@dataclass(frozen=True)
class AuditRecord:
    """One parsed JSONL row: HQPTuner's own envelope, and the event's own fields.

    ``fields`` is everything the line carried beyond the envelope — the shape differs per ``event``, which is
    exactly why it is not itself named field by field here (R1: the envelope is ours to name; the payload is
    per-emitter and lives in the vocabulary below).
    """

    seq: int
    ts: str
    event: str
    fields: audit_types.AuditFields


def resolve_level(value: str) -> int:
    """Return the logging level ``value`` names, INFO when it names nothing.

    A misspelled level in the environment must not stop the daemon from
    starting: the operator wanted different logging, not no application.
    """
    level = logging.getLevelNamesMapping().get(value.strip().upper())
    return level if isinstance(level, int) else logging.INFO


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _is_object_map(value: object) -> TypeGuard[dict[str, audit_types.Json]]:
    return isinstance(value, dict) and all(isinstance(k, str) for k in value)


def _scrub(value: audit_types.Json, path: str, digests: dict[str, str]) -> audit_types.Json:
    """``value`` fit to store: secrets replaced, oversized strings truncated.

    Walks to any depth, because the interesting payloads arrive nested — a
    staged profile save rides inside the ``http`` mapping, not beside it.
    ``digests`` collects the full digest of everything truncated, keyed by the
    dotted path to the field, so one record can carry several.
    """
    if isinstance(value, dict):
        return {k: _scrub_member(k, v, path, digests) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub(v, path, digests) for v in value]
    if isinstance(value, str):
        return _cap(value, path, digests)
    return value


def _cap(value: str, path: str, digests: dict[str, str]) -> str:
    """``value`` cut to the cap, measured in BYTES as the constant says.

    A 100k-character CJK payload is 300 KB and has to count as oversized. Cutting the encoded form can land
    mid-codepoint, so the tail is dropped rather than kept as replacement characters.
    """
    encoded = value.encode("utf-8")
    if len(encoded) <= MAX_VALUE_BYTES:
        return value
    digests[path] = _digest(value)
    return encoded[:MAX_VALUE_BYTES].decode("utf-8", "ignore")


def _scrub_member(key: str, value: audit_types.Json, path: str, digests: dict[str, str]) -> audit_types.Json:
    if key.lower() in _REDACT_KEYS and isinstance(value, str):
        return _REDACTED
    return _scrub(value, f"{path}.{key}" if path else key, digests)


class AuditLog:
    """An append-only JSONL event log. ``path`` of None disables it entirely."""

    def __init__(
        self,
        path: Path | None,
        *,
        max_bytes: int = DEFAULT_MAX_BYTES,
        now: Callable[[], datetime] = utc_now,
    ) -> None:
        """Fix where records land, the size at which the file rolls and the clock ``ts`` is read from.

        The counter resumes from the last record already on disk, so reopening an existing log continues its
        numbering instead of restarting it. Nothing is created here: a log that is never written stays absent.
        """
        self._path = path
        self._max_bytes = max_bytes
        self._now = now
        self._seq = self._resume_seq()

    @property
    def enabled(self) -> bool:
        """Whether a path was configured, and so whether anything is recorded or readable at all.

        The API mounts its read-only log routes only when this is true — with no file there is nothing to serve.
        """
        return self._path is not None

    # --- reading -----------------------------------------------------------

    def records(self) -> list[AuditRecord]:
        """Every record in the CURRENT file, oldest first.

        A rotated-away file is deliberately not merged in: this reads what is live, and the rolled copy sits
        beside it under the same name plus ``.1``. A line that will not parse as JSON is skipped with a warning
        rather than losing the whole tail behind it — the reader answers with what parsed.
        """
        if self._path is None or not self._path.is_file():
            return []
        with reading(WHAT, self._path):
            lines = self._path.read_text(encoding="utf-8").splitlines()
        out: list[AuditRecord] = []
        for line in lines:
            if not line.strip():
                continue
            try:
                raw: object = json.loads(line)
            except ValueError:
                log.warning("audit log: skipping a line that will not parse as JSON")
                continue
            if not _is_object_map(raw):
                log.warning("audit log: skipping a line that did not parse to a JSON object")
                continue
            data = dict(raw)
            seq_raw = data.pop("seq", 0)
            seq = seq_raw if isinstance(seq_raw, int) else 0
            ts_raw = data.pop("ts", "")
            ts = ts_raw if isinstance(ts_raw, str) else ""
            event_raw = data.pop("event", "")
            event = event_raw if isinstance(event_raw, str) else ""
            out.append(AuditRecord(seq=seq, ts=ts, event=event, fields=audit_narrow.narrow_fields(data)))
        return out

    def tail(self, n: int) -> list[AuditRecord]:
        """Return the ``n`` most recent records, newest last."""
        return self.records()[-n:] if n > 0 else []

    def _resume_seq(self) -> int:
        """Return the sequence number to continue from.

        Reopening a log therefore does not restart the counter and make two records look like the same event.
        """
        records = self.records()
        return records[-1].seq if records else 0

    # --- writing -----------------------------------------------------------

    def _rotate(self) -> None:
        if self._path is None:
            return
        with saving(WHAT, self._path):
            if self._path.is_file() and self._path.stat().st_size >= self._max_bytes:
                self._path.replace(self._path.with_suffix(self._path.suffix + ".1"))

    def _write(self, event: str, fields: dict[str, Any]) -> None:
        if self._path is None:
            return
        digests: dict[str, str] = {}
        scrubbed = {k: _scrub_member(k, v, "", digests) for k, v in fields.items()}
        self._seq += 1
        record: dict[str, Any] = {"ts": self._now().isoformat(), "seq": self._seq, "event": event, **scrubbed}
        if digests:
            record["truncated"] = True
            record["full_digests"] = digests
        self._rotate()
        with saving(WHAT, self._path):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")

    # --- the vocabulary ----------------------------------------------------

    def stage(self, http: dict[str, str], live: dict[str, dict[str, str]], dropped: dict[str, Any]) -> None:
        """Record one edit staged into the pending buffer, as THIS request carried it.

        The buffer is a running sum of many requests, so only a per-request record can answer which request put a
        given field into the set that was later applied.
        """
        self._write("stage", {"http": http, "live": live, "dropped": dropped})

    def discard(self, http: dict[str, str], live: dict[str, dict[str, str]]) -> None:
        """Record a discard of the pending buffer, carrying the edits it destroyed.

        Destroying them is the whole effect of the request, so this record is the only surviving copy of what the
        user threw away.
        """
        self._write("discard", {"http": http, "live": live})

    def apply(
        self,
        http: dict[str, str],
        live: dict[str, dict[str, str]],
        switch_to: str | None,
        save: str | None,
        *,
        ok: bool,
    ) -> None:
        """Record an apply: the staged set as it stood at ENTRY.

        The apply clears the buffer, so this is the only surviving copy of what was applied.
        """
        self._write("apply", {"http": http, "live": live, "switch_to": switch_to, "save": save, "ok": ok})

    def profile_write(self, name: str, rows: str, target: str, *, replaced: bool) -> None:
        """Record a ``<matrix_profile>`` save into ``target``, keeping the row payload itself.

        Rows are stored whole alongside their count and digest, so a profile that landed on the wrong name is
        recovered from the log rather than merely described by it. ``replaced`` is read before the edit, because
        the write is what erases the answer. A payload that will not parse as JSON records a count of 0 rather
        than raising: the row set itself is kept verbatim right beside it, so nothing is lost either way.
        """
        row_count = 0
        try:
            parsed = json.loads(rows)
            row_count = len(parsed) if isinstance(parsed, list) else 0
        except ValueError:
            log.warning("profile.write: rows did not parse as JSON")
        self._write(
            "profile.write",
            {
                "name": name,
                "rows": rows,
                "row_count": row_count,
                "rows_digest": _digest(rows),
                "replaced": replaced,
                "target": target,
            },
        )

    def profile_delete(self, name: str, target: str, *, found: bool) -> None:
        """Record a ``<matrix_profile>`` delete from ``target``, and whether that name was there to delete.

        A delete of a name the XML never held is silent otherwise, and is exactly the shape of a mis-typed or
        mis-routed name worth catching.
        """
        self._write("profile.delete", {"name": name, "found": found, "target": target})

    def preset_write(self, name: str, trigger: str, size: int, digest: str, *, overwrote: bool) -> None:
        """Record a preset snapshot being written, naming the ``trigger`` that wrote it.

        Several paths write presets — an explicit save, a profile fan-out, the migration — and they
        produce otherwise identical records, so the trigger is what answers "which of those overwrote mine". The
        snapshot itself is too large to keep, hence ``size`` and ``digest`` rather than the XML.
        """
        self._write(
            "preset.write",
            {"name": name, "trigger": trigger, "size": size, "digest": digest, "overwrote": overwrote},
        )

    def preset_delete(self, name: str, *, was_active: bool) -> None:
        """Record a preset being deleted, and whether it was the active one.

        Deleting the active preset also clears the pointer, so this is the record that explains the ``active.set``
        that follows it.
        """
        self._write("preset.delete", {"name": name, "was_active": was_active})

    def preset_rename(self, name: str, new_name: str, *, was_active: bool) -> None:
        """Record a preset moving from ``name`` to ``new_name``, and whether it was the active one.

        The file under the old name is gone afterwards, so this is the record that answers "which name did this file
        have"; renaming the active preset moves the pointer, and the ``active.set`` that follows is explained here.
        """
        self._write("preset.rename", {"name": name, "new_name": new_name, "was_active": was_active})

    def preset_load(self, name: str, previous_active: str | None) -> None:
        """Record a preset being loaded into the daemon, naming what was active before it.

        A load restores a whole config over the running one; the displaced name is what a rollback needs and the
        pointer no longer holds it.
        """
        self._write("preset.load", {"name": name, "previous_active": previous_active})

    def active_set(self, name: str | None, previous: str | None) -> None:
        """Record the active-preset pointer moving, keeping the name it moved off.

        The pointer is a single overwritten file with no history of its own, and ``None`` here means it was
        cleared rather than pointed somewhere new.
        """
        self._write("active.set", {"name": name, "previous": previous})

    def autopilot_set(self, source: str, *, enabled: bool, previous: bool) -> None:
        """Record auto-pilot's switch moving, naming the ``source`` that moved it.

        Three paths write it — the switch itself, a manual junk-filter write and a config-preset load — and the store
        keeps only the resulting value, so without the source a user who finds auto-pilot off has no way to tell which
        of them did it.
        """
        self._write("autopilot.set", {"source": source, "enabled": enabled, "previous": previous})

    def connection_set(self, host: str, username: str, *, remember: bool) -> None:
        """Record the daemon address and management username being changed while HQPTuner runs.

        A durable write like any other, and the only one that changes which daemon every later record is about, so a
        log read afterwards can tell "the daemon stopped answering" from "we started asking a different one".

        There is no password field, at any depth: the record says a pair was saved and whether it was kept, never
        what it was.
        """
        self._write("connection.set", {"host": host, "username": username, "remember": remember})

    def autopilot_act(self, want: str, engaged: str | None) -> None:
        """Record auto-pilot deciding to move the junk filter, before the write that carries it out.

        Auto-pilot writes through the ordinary live lane, so its ``live.write`` records are indistinguishable from
        the user's own. This is what separates them.
        """
        self._write("autopilot.act", {"want": want, "engaged": engaged})

    def restore_upload(self, filename: str, size: int, digest: str) -> None:
        """Record a config archive arriving for restore, before any of it reaches the daemon.

        The upload replaces the daemon's whole configuration and the bytes are not kept anywhere, so identifying
        them by name, size and digest is all that survives to tell one restore from another.
        """
        self._write("restore.upload", {"filename": filename, "size": size, "digest": digest})

    def state_upload(self, filename: str, size: int, digest: str) -> None:
        """Record a state archive arriving for import, by name, size and digest, before any store is written."""
        self._write("state.upload", {"filename": filename, "size": size, "digest": digest})

    def volume_write(self, source: str, want: str, readback: str | None, *, ok: bool) -> None:
        """Record one volume write, naming the ``source`` that made it.

        Two paths set the playing volume — the volume knob and the live lane's own setter — and they were
        indistinguishable in the log: the knob recorded nothing at all, and the lane's ``live.write`` is one row of a
        table of settings, identical in shape to a filter write. ``readback`` is what State said afterwards, None
        where the write raised.
        """
        self._write("volume.write", {"source": source, "want": want, "readback": readback, "ok": ok})

    def volume_observe(
        self,
        source: str,
        name: str | None,
        fields: dict[str, str | None],
        last_write: str | None,
    ) -> None:
        """Record one volume-bearing reading at the checkpoint ``source`` names.

        ``name`` is the preset where the checkpoint has one, which is what joins the three records of a single load.
        ``last_write`` is the level HQPTuner most recently asked for: a reading that has moved to something other
        than that is a move HQPTuner did not make, which is otherwise unanswerable from a log of readings alone.
        """
        self._write(
            "volume.observe",
            {"source": source, "name": name, "fields": fields, "last_write": last_write},
        )

    def live_write(self, field: str, value: str, readback: str | None, *, ok: bool) -> None:
        """Record one live-lane setting write against the running engine, and what came back.

        A live write leaves no file behind — it changes only the daemon's running state — so this is the only
        trace it ever had. ``ok`` false means the setter raised, and ``readback`` is then absent rather than wrong.
        """
        self._write("live.write", {"field": field, "value": value, "readback": readback, "ok": ok})
