"""What one pass of a persistent apply sent, and how the config it left behind differs from it.

Shared by the lanes that write the config, ``restore`` and ``macconfig``: neither trusts a post's answer, and each
judges its passes by the file read back.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.matrixprofiles import MATRIX_PROFILE_DELETE, MATRIX_PROFILE_SAVE, MATRIX_PROFILES

if TYPE_CHECKING:
    from collections.abc import Callable, Collection

    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.settle import Mark

# A staged edit whose readback lives under a DIFFERENT key: the profile verbs are
# write-only commands, and what proves one landed is the profile list they edit.
_PROVEN_BY = {MATRIX_PROFILE_SAVE: MATRIX_PROFILES, MATRIX_PROFILE_DELETE: MATRIX_PROFILES}

Diff = dict[str, dict[str, str | None]]


def readback_keys(edits: Collection[str]) -> set[str]:
    """Return the keys that prove ``edits``: each field's own, or the one a write-only verb is proven by."""
    return {_PROVEN_BY.get(field, field) for field in edits}


def verified_keys(merged: dict[str, str], intended: dict[str, str]) -> set[str]:
    """Return the fields this apply is entitled to hold itself to.

    The ones it actually wrote, plus the readback key a write-only verb is proven by.

    NOT the whole grounded surface. ``intended`` is the entire running config with
    the edits folded in, so diffing all of it demands that every untouched setting
    survive a daemon restart byte-identically — one field the daemon normalizes on
    its own (or one this build serializes differently than it parses) then wedges
    EVERY apply, forever, on a config the user cannot see is at fault. Applies are
    incremental against the running config (``restore_zip_from_running``), so the
    edits are the contract; the rest of the file is not this apply's business.
    """
    keys = {k for k in merged if k in intended}
    return keys | readback_keys([k for k in merged if k in _PROVEN_BY])


def _same_text(_field: str, want: str | None, got: str | None) -> bool:
    return want == got


@dataclass(frozen=True)
class Submitted:
    """One pass's config: ``intended`` is every field it should produce, ``keys`` the ones the apply answers for.

    ``read`` turns a config read back into the fields ``intended`` is written in. ``same`` says whether a field's wanted
    value and the one read back are the same setting.

    ``unsent`` are the keys this pass had no way to send, so nothing waits for them to land, and ``once`` those another
    pass would send no differently. ``posted`` says whether anything was sent at all, and ``before`` is the config file
    this pass was built on, where the lane has to tell a file the daemon has rewritten from one it has not.
    """

    intended: dict[str, str]
    keys: set[str]
    read: Callable[[bytes], dict[str, str]] = presetconf.read_config
    same: Callable[[str, str | None, str | None], bool] = _same_text
    unsent: frozenset[str] = frozenset()
    once: frozenset[str] = frozenset()
    posted: bool = True
    before: bytes = b""

    def diff(self, realized: dict[str, str]) -> Diff:
        """Return the fields where the running config didn't match what the apply intended."""
        return {
            k: {"want": self.intended.get(k), "got": realized.get(k)}
            for k in self.keys
            if not self.same(k, self.intended.get(k), realized.get(k))
        }

    def landed(self, realized: dict[str, str]) -> bool:
        """Whether everything this pass sent is in the config read back."""
        return self.diff(realized).keys() <= self.unsent

    def verdict(self, xml: bytes) -> PassVerdict:
        """Judge the pass by the config last read back, empty when none was, with every endpoint taken as offered."""
        diff = self.diff(self.read(xml) if xml else {})
        return PassVerdict(diff, {}, repeatable=self.repeatable(diff), posted=self.posted)

    def repeatable(self, diff: Diff) -> bool:
        """Whether another pass could change any of ``diff``."""
        return not diff.keys() <= self.unsent | self.once


@dataclass(frozen=True)
class UnfixableDevice:
    """An intended output endpoint absent from the daemon's offered endpoints, beside the endpoints it offers."""

    want: str | None
    available: list[str]


@dataclass(frozen=True)
class ReplacedDevice:
    """An output device HQPlayer put another in place of, by name: the one ``wanted`` and the one ``in_use``."""

    field: str
    wanted: str
    in_use: str


@dataclass(frozen=True)
class PassVerdict:
    """One judged pass: what diverged, and the gone endpoints, by field, that make the divergence final.

    ``replaced`` are the output devices HQPlayer replaced, which ``diff`` leaves out: nothing is left to do for them.

    ``repeatable`` says whether another pass could change any of it, and ``posted`` whether this one sent anything.
    ``advanced`` is a pass that did its part of a write that takes several, so it does not count against the retries.
    """

    diff: Diff
    unfixable: dict[str, UnfixableDevice]
    repeatable: bool
    posted: bool
    replaced: list[ReplacedDevice] = field(default_factory=list)
    advanced: bool = False

    @property
    def final(self) -> bool:
        """Whether another pass could not change the answer: nothing left it could fix, or an endpoint is gone."""
        return not self.repeatable or bool(self.unfixable)


@dataclass(frozen=True)
class FormRun:
    """Every pass of one form: the verdict on the last one judged, None when none got through, and how many it took.

    ``saved_profile`` is the staged profile save as a Mac daemon was sent it, None when there was none.
    """

    verdict: PassVerdict | None
    attempts: int
    saved_profile: str | None = None


class WriteForm(ABC):
    """One route a persistent apply writes through, driven pass by pass until it lands or gives up (``restore``)."""

    @abstractmethod
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: Mark | None) -> Submitted:
        """Send one pass built on ``backup``, the settings archive as it stands, and say what it should produce."""

    @abstractmethod
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether a config read back is as far as this pass gets."""

    @abstractmethod
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Say how the config last read back, empty when none was, differs from what the pass sent."""
