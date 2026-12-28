"""One persistent apply on a Mac daemon, split over the forms that carry it: ``/config``, ``/matrix``, profile verbs.

Each form gets its own passes and its own wait for the daemon, and one report answers for all of them. The matrix fields
go second, because the ``pipelines`` setting decides how many rows the ``/matrix`` page has. The profile verbs go last,
once whatever a post restarted has settled.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from hqptuner.conf.mac import matrixform, uploads
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.conf.matrixpayload import parse_delete
from hqptuner.conf.matrixprofiles import MATRIX_PROFILE_DELETE, MATRIX_PROFILE_SAVE
from hqptuner.lanes.http import macconfig
from hqptuner.lanes.http.macmatrix import MatrixForm
from hqptuner.lanes.http.macprofiles import DeleteForm, ProfileList, SaveForm
from hqptuner.lanes.http.readback import FormRun, PassVerdict, Submitted, WriteForm, readback_keys

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Awaitable, Callable, Collection, Mapping

    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes import settle
    from hqptuner.lanes.http.readback import Diff, ReplacedDevice, UnfixableDevice

    #: Runs one form's passes to their end (``restore``).
    Passes = Callable[[WriteForm], Awaitable[FormRun]]

_VERBS = frozenset({MATRIX_PROFILE_DELETE, MATRIX_PROFILE_SAVE})


def by_path(mgr: ConnectionManager, carried: Mapping[str, bytes]) -> dict[str, bytes]:
    """Return the parked uploads by the path a staged row names each with, from their restore-archive members."""
    return {f"{mgr.cfg.hqp_home}/{member.rpartition('/')[2]}": data for member, data in carried.items()}


def shipped(mgr: ConnectionManager, edits: Mapping[str, str], carried: Mapping[str, bytes]) -> dict[str, bytes]:
    """Return the parked uploads an applied batch of ``edits`` sent: the ones its pipeline table names."""
    used = uploads.used_by(edits.get(MATRIX_PIPELINES, "[]"), by_path(mgr, carried))
    return {member: data for member, data in carried.items() if by_path(mgr, {member: data}).keys() <= used}


@dataclass(frozen=True)
class Asked:
    """What one apply asks of a Mac daemon.

    ``edits`` are the staged fields, ``live`` the settings changed live and ``pinned`` the ones every config write sets.
    ``playing`` is the matrix profile the listener is on and is to stay on, empty for none, and ``parked`` are the
    uploads by the paths they go by.
    """

    edits: dict[str, str]
    live: dict[str, str]
    pinned: dict[str, str]
    playing: str
    parked: dict[str, bytes]

    @property
    def matrix(self) -> dict[str, str]:
        """The staged fields the ``/matrix`` page carries."""
        return {name: value for name, value in self.edits.items() if matrixform.is_matrix_field(name)}

    @property
    def verbs(self) -> dict[str, str]:
        """The staged profile save and delete."""
        return {name: value for name, value in self.edits.items() if name in _VERBS}

    @property
    def rest(self) -> dict[str, str]:
        """Every other staged field, which goes through ``/config``."""
        return {name: value for name, value in self.edits.items() if name not in {**self.matrix, **self.verbs}}

    def config_form(self, edits: dict[str, str]) -> macconfig.MacForm:
        """Return the ``/config`` form for ``edits``, the live and the pinned settings along with them."""
        return macconfig.MacForm(edits, {**self.live, **edits, **self.pinned})


class Opening(WriteForm):
    """What a matrix apply reads before its first post: the running config, its matrix, and what was changed live.

    A form that posts nothing, so the reads get the same passes as any write.
    """

    def __init__(self, asked: Asked) -> None:
        """Take the apply this opens."""
        self._asked = asked
        self.unsaved: dict[str, str] = {}
        self._source: matrixform.Source | None = None
        self.profiles = ProfileList(frozenset())

    @property
    def source(self) -> matrixform.Source:
        """What the matrix forms are filled from, once the reads are done."""
        if self._source is None:
            raise RuntimeError
        return self._source

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Read what the apply starts from; an edit that cannot be written is refused here, before anything is sent."""
        xml = macconfig.running_config(backup)
        asked = self._asked
        # before the first post, because a /config post ends the profile the page shows
        page = await mgr.require_http().matrix_page()
        running = matrixform.running_of(xml, page, asked.playing)
        self.profiles = ProfileList(page.profiles)
        # a restart registers the file's profiles again, so one listed now is no longer deleted
        mgr.readings.deleted_matrix_profiles -= page.profiles
        self._source = matrixform.source_of(xml, running, asked.matrix, asked.verbs, asked.parked)
        self.unsaved = await macconfig.unsaved_live(mgr, xml, asked.live)
        return Submitted({}, set(), posted=False)

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Nothing was sent, so there is nothing to wait for."""
        return True

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Nothing was sent, so nothing can differ."""
        return sent.verdict(xml)


class MacBatch:
    """The forms of one apply, run in order, and the one report over them."""

    def __init__(self, asked: Asked, passes: Passes) -> None:
        """Take what is asked, and what runs a form to its end."""
        self._asked = asked
        self._passes = passes
        self._attempts = 1
        self._posted = False
        #: Whether a form's every pass died on the wire: the daemon is gone, and no form after it is tried.
        self._dropped = False
        self._replaced: list[ReplacedDevice] = []
        self._unfixable: dict[str, UnfixableDevice] = {}
        self._diff: Diff = {}
        self._saved_profile: str | None = None
        #: The staged matrix fields and verbs no form has answered for yet.
        self._open = {**asked.matrix, **asked.verbs}

    async def run(self) -> FormRun:
        """Send every form the apply needs; the verdict is None when nothing at all got through."""
        asked = self._asked
        if not asked.matrix and not asked.verbs:
            return await self._passes(asked.config_form(asked.edits))
        await self._send_all()
        if self._dropped and not self._posted:
            return FormRun(None, self._attempts)
        for name, value in self._open.items():
            for key in readback_keys([name]):
                self._diff.setdefault(key, {"want": value, "got": None})
        verdict = PassVerdict(
            self._diff, self._unfixable, repeatable=False, posted=self._posted, replaced=self._replaced
        )
        return FormRun(verdict, self._attempts, self._saved_profile)

    async def _send_all(self) -> None:
        opening = Opening(self._asked)
        await self._send(opening, ())
        if self._dropped:
            return
        # the live settings count as edits, so the form goes out for them where it can say none of the staged ones
        config = {**opening.unsaved, **self._asked.rest}
        if config:
            await self._send(self._asked.config_form(config), ())
        if self._asked.matrix:
            await self._send(MatrixForm(opening.source), self._asked.matrix)
        await self._send_verbs(opening)

    async def _send_verbs(self, opening: Opening) -> None:
        if self._posted:
            opening.profiles.posted()
        verbs, forms = self._asked.verbs, (opening.source, opening.profiles)
        save = SaveForm(*forms, verbs[MATRIX_PROFILE_SAVE]) if MATRIX_PROFILE_SAVE in verbs else None
        if MATRIX_PROFILE_DELETE in verbs:
            name, _ = parse_delete(verbs[MATRIX_PROFILE_DELETE])
            await self._send(DeleteForm(*forms, name, then=save), [MATRIX_PROFILE_DELETE])
        # last of all: a restart after it could drop a profile the daemon holds in memory alone
        if save is not None and await self._send(DeleteForm(*forms, save.name, then=save, staged=False), ()):
            await self._send(save, [MATRIX_PROFILE_SAVE])
            self._saved_profile = save.value

    async def _send(self, form: WriteForm, answers_for: Collection[str]) -> bool:
        """Run one form, and take its verdict as the answer for the staged fields it ``answers_for``.

        Answers whether all of it landed.
        """
        if self._dropped:
            return False
        ran = await self._passes(form)
        self._attempts = max(self._attempts, ran.attempts)
        if ran.verdict is None:
            self._dropped = True
            return False
        for name in answers_for:
            self._open.pop(name, None)
        self._diff |= ran.verdict.diff
        self._unfixable |= ran.verdict.unfixable
        self._replaced += ran.verdict.replaced
        self._posted |= ran.verdict.posted
        return not ran.verdict.diff
