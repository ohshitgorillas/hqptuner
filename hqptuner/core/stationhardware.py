"""Writing the Hardware answers into every station HQPTuner's store holds.

The answers are ``<engine>`` attribute overrides (``cuda``, ``multicore``, ``ecores``, ``cuda_dev``, ``cuda_cdev``)
that the caller has validated with ``engineconf.validate_overrides``. Each stored file takes them through
``engineconf.set_engine_attrs``, which leaves every other byte as it was; a station that already holds the answers is
not written. The write is audited as a ``hardware`` write.

One station that cannot be written does not stop the rest: its outcome names the reason and the loop goes on.
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import engineconf

if TYPE_CHECKING:
    from hqptuner.presets.store.presets import PresetStore

log = logging.getLogger(__name__)


class Outcome(enum.Enum):
    """What a hardware write did to one station."""

    WRITTEN = "written"
    UNCHANGED = "unchanged"
    FAILED = "failed"


@dataclass(frozen=True)
class StationHardware:
    """One station's outcome of a hardware write, with the reason when it failed."""

    name: str
    outcome: Outcome
    reason: str = ""


def _write_one(store: PresetStore, name: str, overrides: dict[str, str]) -> StationHardware:
    """Write ``overrides`` into the station ``name``, raising what the store or the document refuses."""
    before = store.read(name)
    after = engineconf.set_engine_attrs(before, overrides)
    if after == before:
        return StationHardware(name, Outcome.UNCHANGED)
    store.save(name, after, trigger="hardware")
    return StationHardware(name, Outcome.WRITTEN)


def write_everywhere(store: PresetStore, overrides: dict[str, str]) -> list[StationHardware]:
    """Write ``overrides`` into every stored station and return each station's outcome, in the store's order."""
    outcomes: list[StationHardware] = []
    for name in store.names():
        try:
            outcomes.append(_write_one(store, name, overrides))
        except (ValueError, OSError) as exc:
            log.warning("hardware answers not written to station %r: %s", name, exc)
            outcomes.append(StationHardware(name, Outcome.FAILED, str(exc)))
    return outcomes
