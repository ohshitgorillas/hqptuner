"""The speaker settings a preset load left running on a Mac daemon, which are not the loaded preset's.

A load there has no form for the preset's ``<speakers>``, so the ones running before it stay in the config file, which
is what a save and an auto-save copy. The user can change them in that file later. So this records the preset and what
the load left, for a save to tell the two apart. It outlives a restart of HQPTuner, because the file does.

One JSON file in the preset store's directory, there only once a preset was loaded on a Mac.
"""

from __future__ import annotations

import json
import threading
from typing import TYPE_CHECKING

from hqptuner import atomicwrite
from hqptuner.conf.mac import ownelements
from hqptuner.config import PRESET_STORE
from hqptuner.presets.store.jsonfile import read_stamped
from hqptuner.presets.store.presets import PresetSchemaError
from hqptuner.unwritable import reading, saving

if TYPE_CHECKING:
    from pathlib import Path

FILE = "left-speakers.json"
_SCHEMA = 1


def _too_new(stamp: int) -> PresetSchemaError:
    return PresetSchemaError(stamp=stamp, understood=_SCHEMA, what="these presets")


class LeftSpeakers:
    """What the last landed load left as speaker settings, in one JSON file under the preset store's ``directory``."""

    def __init__(self, directory: Path) -> None:
        """Bind the record to its file in ``directory``, which is not touched until a preset is loaded."""
        self._path = directory / FILE
        self._lock = threading.Lock()

    def _write(self, record: dict[str, str]) -> None:
        with saving(PRESET_STORE.what, self._path):
            self._path.parent.mkdir(parents=True, exist_ok=True)
            text = json.dumps({"schema": _SCHEMA, **record})
            atomicwrite.write(self._path, text.encode(), mode=atomicwrite.SHARED_MODE)

    def record(self, preset: str, running: bytes) -> None:
        """Record that a load of ``preset`` left the speaker settings of the config ``running``, or that it has none."""
        with self._lock:
            self._write({"preset": preset, "speakers": ownelements.speakers_element(running)})

    def still_left(self, preset: str, running: bytes) -> bool:
        """Whether the config ``running`` still has the speaker settings a load of ``preset`` left.

        False for any other preset. Once they say something else the user changed them, and the record ends.
        """
        with self._lock:
            with reading(PRESET_STORE.what, self._path):
                stored = read_stamped(self._path, store="preset", schema=_SCHEMA, too_new=_too_new)
            left = stored.get("speakers") if isinstance(stored, dict) and stored.get("preset") == preset else None
            if not isinstance(left, str):
                return False
            same = ownelements.same_speakers(left, ownelements.speakers_element(running))
            if not same:
                self._write({})
            return same
