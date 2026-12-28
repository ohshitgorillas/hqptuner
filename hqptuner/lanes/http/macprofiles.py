"""The matrix-profile verbs of a persistent apply on a Mac daemon: ``POST /matrix/delete`` and ``/matrix/save``.

A form post keeps a profile in the daemon's memory and its config file does not follow (docs/matrix-spec.md, "Probe
findings — saved matrix profiles do not persist"), so what proves a verb is the profile list on the ``/matrix`` page.
That list is empty for a while after a restart, so it is settled before each verb is sent.
"""

from __future__ import annotations

import json
from abc import abstractmethod
from typing import TYPE_CHECKING, ClassVar, override

from hqptuner.conf import presetconf
from hqptuner.conf.matrixpayload import parse_save
from hqptuner.conf.matrixprofiles import MATRIX_PROFILES, profile_names
from hqptuner.lanes import settle
from hqptuner.lanes.http import macconfig
from hqptuner.lanes.http.readback import PassVerdict, Submitted, WriteForm

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.conf.mac.matrixform import Filled, MatrixPage, Source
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

        ``asked`` are the names a verb already sent may have taken out or put in, so a list may differ in them.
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


class _VerbForm(WriteForm):
    """One profile verb, sent as the whole form with ``profile`` set to the name."""

    action: ClassVar[str]

    def __init__(self, source: Source, profiles: ProfileList, name: str) -> None:
        """Take what the form is filled from, the list that proves the verb, and the profile it is for."""
        self._source = source
        self._profiles = profiles
        self.name = name
        #: The name, once the verb was sent for it.
        self._asked: frozenset[str] = frozenset()
        self._landed = False

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Send the verb, unless the settled list says it is done already or the form cannot say it."""
        unsent = Submitted({}, set(), unsent=frozenset({MATRIX_PROFILES}), posted=False)
        xml = macconfig.running_config(backup)
        in_file = profile_names(xml)
        listed = await self._profiles.settle(mgr, in_file, asked=self._asked)
        if listed is None:
            return unsent
        if self._done(listed):
            self._land(mgr, xml)
            return Submitted({}, set(), posted=False)
        page = await mgr.require_http().matrix_page()
        filled = self._fill(page, listed)
        if filled is None:
            return unsent
        if not self._asked:
            self._audit(mgr, xml)
        self._asked = frozenset({self.name})
        self._sending((listed & in_file) - self._asked)
        self._profiles.posted()
        body = filled.body(page, profile=self.name)
        await settle.submit_matrix(mgr, body, page.file_parts({}), mark=mark, action=self.action)
        return Submitted({}, set())

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether the page's list shows the verb landed."""
        if sent.posted and not self._landed:
            listed = await _listed(mgr)
            if self._shows(listed):
                self._land(mgr, xml)
        return self._landed or not sent.posted

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Report a verb that never showed under the profile list."""
        diff: Diff = {} if self._landed else {MATRIX_PROFILES: self._missing()}
        return PassVerdict(diff, {}, repeatable=sent.repeatable(diff), posted=sent.posted)

    @abstractmethod
    def _done(self, listed: frozenset[str]) -> bool:
        """Whether a settled list says there is nothing left to send."""

    @abstractmethod
    def _fill(self, page: MatrixPage, listed: frozenset[str]) -> Filled | None:
        """Return the page filled in, or None when the verb cannot be sent on it."""

    @abstractmethod
    def _shows(self, listed: frozenset[str] | None) -> bool:
        """Whether a list read after the post, None when the page was not served, shows the verb landed."""

    @abstractmethod
    def _audit(self, mgr: ConnectionManager, xml: bytes) -> None:
        """Record the verb against the config ``xml`` it is sent on."""

    @abstractmethod
    def _missing(self) -> dict[str, str | None]:
        """Return what the list was to say of the name, and what it says instead."""

    def _sending(self, others: frozenset[str]) -> None:
        """Note the ``others`` that both the settled list and the config file hold, right before the post."""

    def _land(self, mgr: ConnectionManager, xml: bytes) -> None:
        self._landed = True
        self._record(mgr, xml)

    @abstractmethod
    def _record(self, mgr: ConnectionManager, xml: bytes) -> None:
        """Keep what a landed verb changes, the config ``xml`` being the one last read."""


class DeleteForm(_VerbForm):
    """One profile delete.

    ``then`` is a save to follow it, which has to be one the form can say, or it would cost the user the stored profile.
    ``staged`` says the user asked for the delete; otherwise it only makes room for that save.
    """

    action = "delete"

    def __init__(
        self, source: Source, profiles: ProfileList, name: str, *, then: SaveForm | None = None, staged: bool = True
    ) -> None:
        """Take what the form is filled from, the list that proves the delete, the profile, and why it goes."""
        super().__init__(source, profiles, name)
        self._then = then
        self._staged = staged
        self._others: frozenset[str] = frozenset()
        self._absent = 0

    @override
    def _done(self, listed: frozenset[str]) -> bool:
        return self.name not in listed

    @override
    def _fill(self, page: MatrixPage, listed: frozenset[str]) -> Filled | None:
        blocked = self._then is not None and self._then.filled(page) is None
        return None if blocked else self._source.fill(page)

    @override
    def _sending(self, others: frozenset[str]) -> None:
        self._others = others
        self._absent = 0

    @override
    def _shows(self, listed: frozenset[str] | None) -> bool:
        # with no other to look for, an empty list may only be a restart, so the name has to be missing for a while
        gone = listed is not None and self.name not in listed and listed >= self._others
        self._absent = self._absent + 1 if gone else 0
        return self._absent >= (1 if self._others else _READS)

    @override
    def _audit(self, mgr: ConnectionManager, xml: bytes) -> None:
        if self._staged:
            presetconf.audit_profile_delete(mgr.audit, xml, self.name, presetconf.CONFIG_TARGET)

    @override
    def _missing(self) -> dict[str, str | None]:
        return {"want": None, "got": self.name}

    @override
    def _record(self, mgr: ConnectionManager, xml: bytes) -> None:
        if not self._asked:
            self._audit(mgr, xml)
        mgr.readings.deleted_matrix_profiles.add(self.name)


class SaveForm(_VerbForm):
    """One profile save, carrying the rows it was staged with, each uploaded filter by the name the daemon gave it.

    Built once the ``/matrix`` form has run, which is what sends the uploads. A save that uses one without a name is not
    sent, because the profile would point at a file the daemon does not have.

    ``/matrix/save`` does nothing to a name in use and answers 200 all the same, so the name has to be off the list
    first.
    """

    action = "save"

    def __init__(self, source: Source, profiles: ProfileList, value: str) -> None:
        """Take what the form is filled from, the list that proves the save, and the save as it was staged."""
        payload = parse_save(value)
        super().__init__(source, profiles, payload.name)
        self._rows = source.uploads.named(payload.rows)
        #: The save as it is sent, in the shape it was staged in.
        self.value = json.dumps({**payload._asdict(), "rows": self._rows or payload.rows})

    def filled(self, page: MatrixPage) -> Filled | None:
        """Return ``page`` filled in with the rows of the save, or None when it cannot say them."""
        return None if self._rows is None else self._source.fill_rows(page, self._rows)

    @override
    def _done(self, listed: frozenset[str]) -> bool:
        return self.name in listed and self.name in self._asked

    @override
    def _fill(self, page: MatrixPage, listed: frozenset[str]) -> Filled | None:
        return None if self.name in listed else self.filled(page)

    @override
    def _shows(self, listed: frozenset[str] | None) -> bool:
        return listed is not None and self.name in listed

    @override
    def _audit(self, mgr: ConnectionManager, xml: bytes) -> None:
        presetconf.audit_profile_write(mgr.audit, xml, self.value, presetconf.CONFIG_TARGET)

    @override
    def _missing(self) -> dict[str, str | None]:
        return {"want": self.name, "got": None}

    @override
    def _record(self, mgr: ConnectionManager, xml: bytes) -> None:
        mgr.readings.deleted_matrix_profiles.discard(self.name)
