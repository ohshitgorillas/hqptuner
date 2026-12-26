"""The output devices the user prefers while HQPlayer plays to the ones it put in their place.

A Mac daemon replaces a device it does not list and writes the replacement into its own config file. That file is what
a save and an auto-save copy, so this records, per page field, the device the user chose and the one in use, for the
copy to name the first. It outlives a restart of HQPTuner, because the daemon goes on running on the replacement.

One JSON file in the preset store's directory, there only once a device was replaced.
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING

from hqptuner import atomicwrite
from hqptuner.conf.mac import outputdevice
from hqptuner.config import PRESET_STORE
from hqptuner.presets.store.jsonfile import read_stamped
from hqptuner.presets.store.presets import PresetSchemaError
from hqptuner.unwritable import reading, saving

if TYPE_CHECKING:
    from pathlib import Path

    from hqptuner.conf.mac.outputdevice import Identity

FILE = "preferred-devices.json"
_SCHEMA = 1


@dataclass(frozen=True)
class _Replacement:
    """A device the user prefers, and the one in use instead of it."""

    preferred: Identity
    in_use: Identity


def _identity(stored: object) -> Identity:
    """Return a stored identity with the attributes that are strings; empty when it is none."""
    if not isinstance(stored, dict):
        return {}
    return {key: value for key, value in stored.items() if isinstance(key, str) and isinstance(value, str)}


def _clean(stored: object) -> dict[str, _Replacement]:
    """Return the replacements a read file holds by page field, one with either identity missing left out."""
    entries = stored.get("devices") if isinstance(stored, dict) else None
    found: dict[str, _Replacement] = {}
    for field in outputdevice.FIELDS:
        entry = entries.get(field) if isinstance(entries, dict) else None
        if isinstance(entry, dict):
            found[field] = _Replacement(_identity(entry.get("preferred")), _identity(entry.get("in_use")))
    return {field: entry for field, entry in found.items() if entry.preferred and entry.in_use}


def _too_new(stamp: int) -> PresetSchemaError:
    return PresetSchemaError(stamp=stamp, understood=_SCHEMA, what="these presets")


class PreferredDevices:
    """The replaced output devices, in one JSON file under the preset store's ``directory``."""

    def __init__(self, directory: Path) -> None:
        """Bind the record to its file in ``directory``, which is not touched until a device is replaced."""
        self._path = directory / FILE
        self._lock = threading.Lock()

    def _read(self) -> dict[str, _Replacement]:
        with reading(PRESET_STORE.what, self._path):
            return _clean(read_stamped(self._path, store="preset", schema=_SCHEMA, too_new=_too_new))

    def _write(self, field: str, entry: _Replacement | None) -> None:
        """Store ``entry`` for ``field``, or drop the field's with None; nothing is written when nothing changes."""
        entries = self._read()
        if entries.get(field) == entry:
            return
        entries.pop(field, None)
        if entry is not None:
            entries[field] = entry
        text = json.dumps({"schema": _SCHEMA, "devices": {name: asdict(kept) for name, kept in entries.items()}})
        with saving(PRESET_STORE.what, self._path):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            atomicwrite.write(self._path, text.encode(), mode=atomicwrite.SHARED_MODE)

    def record(self, field: str, *, wanted: Identity, in_use: Identity, chosen: bool) -> None:
        """Record what an apply made of one device: ``wanted`` is the one to keep, ``in_use`` the one the file names.

        ``chosen`` says the user picked ``wanted`` in that apply, which ends any earlier replacement. When nobody
        picked it and it is itself a replacement, the device preferred before it still is.
        """
        with self._lock:
            entry = self._read().get(field)
            if entry is not None and (chosen or not outputdevice.same_device(entry.in_use, wanted)):
                entry = None
            if not outputdevice.same_device(wanted, in_use):
                entry = _Replacement(wanted if entry is None else entry.preferred, in_use)
            self._write(field, entry)

    def restored(self, xml: bytes) -> bytes:
        """Return the running config ``xml`` naming each preferred device where it holds that device's replacement.

        A config that names a third device means the user picked it somewhere else, so it is kept and the record ends.
        """
        with self._lock:
            for field, entry in self._read().items():
                running = outputdevice.read_identity(xml, field)
                if outputdevice.same_device(entry.in_use, running):
                    xml = outputdevice.write_identity(xml, field, entry.preferred)
                elif running:
                    self._write(field, None)
        return xml
