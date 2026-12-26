"""What one pass of a persistent apply sent, and how the config it left behind differs from it.

Shared by the lanes that write the config, ``restore`` and ``macconfig``: neither trusts a post's answer, and each
judges its passes by the file read back.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.matrixprofiles import MATRIX_PROFILE_DELETE, MATRIX_PROFILE_SAVE, MATRIX_PROFILES

if TYPE_CHECKING:
    from collections.abc import Callable

# A staged edit whose readback lives under a DIFFERENT key: the profile verbs are
# write-only commands, and what proves one landed is the profile list they edit.
_PROVEN_BY = {MATRIX_PROFILE_SAVE: MATRIX_PROFILES, MATRIX_PROFILE_DELETE: MATRIX_PROFILES}

Diff = dict[str, dict[str, str | None]]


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
    return keys | {_PROVEN_BY[k] for k in merged if k in _PROVEN_BY}


def _same_text(_field: str, want: str | None, got: str | None) -> bool:
    return want == got


@dataclass(frozen=True)
class Submitted:
    """One pass's config: ``intended`` is every field it should produce, ``keys`` the ones the apply answers for.

    ``read`` turns a config read back into the fields ``intended`` is written in. ``same`` says whether a field's wanted
    value and the one read back are the same setting.
    """

    intended: dict[str, str]
    keys: set[str]
    read: Callable[[bytes], dict[str, str]] = presetconf.read_config
    same: Callable[[str, str | None, str | None], bool] = _same_text

    def diff(self, realized: dict[str, str]) -> Diff:
        """Return the fields where the running config didn't match what the apply intended."""
        return {
            k: {"want": self.intended.get(k), "got": realized.get(k)}
            for k in self.keys
            if not self.same(k, self.intended.get(k), realized.get(k))
        }


@dataclass(frozen=True)
class UnfixableDevice:
    """An intended output endpoint absent from the daemon's offered endpoints, beside the endpoints it offers."""

    want: str | None
    available: list[str]


@dataclass(frozen=True)
class PassVerdict:
    """One judged pass: what diverged, and the gone endpoints, by field, that make the divergence final."""

    diff: Diff
    unfixable: dict[str, UnfixableDevice]

    @property
    def final(self) -> bool:
        """Whether another pass could not change the answer: converged, or an endpoint is gone."""
        return not self.diff or bool(self.unfixable)
