"""The USB listings check of the Station builder: of two listings of one device, the one that went is the station's.

The user unplugs the DAC and the check rescans the devices. The listing that disappeared is the station's device; the
survivor is the one not wanted. Both gone, or neither gone, is the failure verdict, and says which. The check stores
nothing about either listing: the builder writes the verdict into its own copy.

The rescan runs inside the rescan bracket, so the live settings it drops go back, and runs when tapped whatever is
playing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.core.checks import netchecks, rescanbracket
from hqptuner.core.checks.rescanbracket import Rescanned
from hqptuner.fields import query

if TYPE_CHECKING:
    from hqptuner.core.manager import ConnectionManager

BOTH_GONE = "both listings are gone"
NEITHER_GONE = "neither listing is gone"


class NoDeviceFieldError(ValueError):
    """The backend names no device field, so it has no listings to compare."""

    def __init__(self, backend: str) -> None:
        """Name the backend."""
        super().__init__(f"backend {backend!r} has no device listings")
        self.backend = backend


@dataclass(frozen=True)
class Station:
    """The listing that went: the station's device."""

    device: str


@dataclass(frozen=True)
class Failed:
    """The check could not tell: both listings are gone, or neither is."""

    reason: str


type Verdict = Station | Failed


def verdict(first: str, second: str, offered: list[str]) -> Verdict:
    """Return the verdict on two listings of one device, given the listings offered after the rescan."""
    first_gone, second_gone = first not in offered, second not in offered
    if first_gone and second_gone:
        return Failed(reason=BOTH_GONE)
    if first_gone:
        return Station(device=first)
    if second_gone:
        return Station(device=second)
    return Failed(reason=NEITHER_GONE)


async def usb_listings(mgr: ConnectionManager, backend: str, first: str, second: str) -> Rescanned[Verdict]:
    """Rescan the daemon's devices and answer the verdict on ``first`` and ``second`` among ``backend``'s listings."""
    field = query.device_field(backend)
    if field is None:
        raise NoDeviceFieldError(backend)

    rescanned = await rescanbracket.run(mgr, lambda: netchecks.offered(mgr, field))
    offered = [listing.value for listing in rescanned.answer]
    return Rescanned(verdict(first, second, offered), rescanned.restored)
