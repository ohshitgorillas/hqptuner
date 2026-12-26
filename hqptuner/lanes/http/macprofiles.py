"""The matrix-profile verbs of a persistent apply on a Mac daemon: ``POST /matrix/delete``.

A form post keeps a profile in the daemon's memory and its config file does not follow (docs/matrix-spec.md, "Probe
findings — saved matrix profiles do not persist"), so what proves a verb is the profile list on the ``/matrix`` page.
That list is empty for a while after a restart, so it is settled before each verb is sent.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from hqptuner.conf import presetconf
from hqptuner.conf.matrixprofiles import MATRIX_PROFILES, profile_names
from hqptuner.lanes import settle
from hqptuner.lanes.http import macconfig
from hqptuner.lanes.http.readback import PassVerdict, Submitted, WriteForm

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.conf.mac.matrixform import Source
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.http.readback import Diff

#: How many reads in a row have to agree where a single one may only be a restart.
_READS = 3


async def _listed(mgr: ConnectionManager) -> frozenset[str] | None:
    """Return the profiles the ``/matrix`` page lists now, or None while the daemon is mid-restart."""
    page = await settle.reread(mgr, mgr.require_http().matrix_page())
    return None if page is None else page.profiles


class ProfileList:
    """The profiles the daemon lists, settled over the restart any post may cause."""

    def __init__(self, first: frozenset[str]) -> None:
        """Take the names on the page as it stood before the apply's first post."""
        self._names = first
        self._stale = False
        self._restarted = False

    def posted(self) -> None:
        """Note that something was posted, so the list may be another by now."""
        self._stale = self._restarted = True

    async def settle(
        self, mgr: ConnectionManager, in_file: set[str], *, asked: frozenset[str] = frozenset()
    ) -> frozenset[str] | None:
        """Return the daemon's profiles once its list can be believed, or None when that never came.

        ``in_file`` are the config file's profiles, which a restart registers again. Until something was posted, the
        first list to name any profile is it. After that the list has to name everything expected, or be the one from
        before, which says the daemon did not restart. Three empty lists in a row stand when nothing is expected.

        ``asked`` are the names a delete already sent may have taken out, so a list may lack them.
        """
        if self._names and not self._stale:
            return self._names
        gone = mgr.readings.deleted_matrix_profiles
        expected, before = in_file - gone, self._names - gone
        empty = 0

        def stands(names: frozenset[str]) -> bool:
            if not names:
                return empty >= _READS and not expected
            return not self._restarted or names >= expected - asked or names | asked == before | asked

        async def probe() -> tuple[frozenset[str]] | None:
            nonlocal empty
            names = await _listed(mgr)
            empty = empty + 1 if names == frozenset() else 0
            return (names,) if names is not None and stands(names) else None

        found = await settle.poll_until(mgr, probe, interval=settle.HTTP_READY_INTERVAL)
        if found is None:
            return None
        self._names, self._stale = found[0], False
        return self._names


class DeleteForm(WriteForm):
    """One profile delete, sent as the whole form with ``profile`` set to the name."""

    def __init__(self, source: Source, profiles: ProfileList, name: str) -> None:
        """Take what the form is filled from, the list that proves it, and the profile to delete."""
        self._source = source
        self._profiles = profiles
        self._name = name
        #: The name, once a delete of it was sent.
        self._asked: frozenset[str] = frozenset()
        self._others: frozenset[str] = frozenset()
        self._absent = 0
        self._landed = False

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the delete, unless the daemon does not list the profile, which is deleted already."""
        xml = macconfig.running_config(backup)
        in_file = profile_names(xml)
        listed = await self._profiles.settle(mgr, in_file, asked=self._asked)
        if listed is None:
            return Submitted({}, set(), unsent=frozenset({MATRIX_PROFILES}), posted=False)
        if not self._asked:
            presetconf.audit_profile_delete(mgr.audit, xml, self._name, presetconf.CONFIG_TARGET)
        if self._name not in listed:
            self._prove(mgr)
            return Submitted({}, set(), posted=False)
        self._asked = frozenset({self._name})
        self._others = (listed & in_file) - self._asked
        self._absent = 0
        page = await mgr.require_http().matrix_page()
        body = self._source.fill(page).body(page, profile=self._name)
        self._profiles.posted()
        await settle.submit_matrix(mgr, body, page.file_inputs, mark=mark, action="delete")
        return Submitted({}, set())

    def _prove(self, mgr: ConnectionManager) -> None:
        self._landed = True
        mgr.readings.deleted_matrix_profiles.add(self._name)

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether the page lists the others without this one.

        With no other to look for, an empty list may only be a restart, so the name has to be missing three reads in a
        row.
        """
        if self._landed or not sent.posted:
            return True
        listed = await _listed(mgr)
        gone = listed is not None and self._name not in listed and listed >= self._others
        self._absent = self._absent + 1 if gone else 0
        if self._absent >= (1 if self._others else _READS):
            self._prove(mgr)
        return self._landed

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Report a delete that never showed under the profile list."""
        diff: Diff = {} if self._landed else {MATRIX_PROFILES: {"want": None, "got": self._name}}
        return PassVerdict(diff, {}, repeatable=sent.repeatable(diff), posted=sent.posted)
