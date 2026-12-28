"""Persistent config write lane (HTTP 8088) — a self-contained lane with its own retry/verify loop.

The lane writes by **restore**, not by form POST: build an archive whose working ``hqplayerd.xml`` is the running config
with the staged edits applied, push it to ``POST /restore`` (scope=system), and let the daemon self-restart. That is the
only route that can express settings the daemon's own ``/config`` form renders lossily (``volume_fixed``'s 0/1/2 domain
behind a bare checkbox).

Every apply is incremental against the RUNNING config, never a rebuild from the active preset's snapshot: a rebuild
resets every field the user did not stage in that particular apply, so sequential applies clobber each other. See
``presetzip.restore_zip_from_running``.
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import TYPE_CHECKING, Literal, override

import httpx

from hqptuner import voltrace
from hqptuner.conf import engineconf, httpauth, presetconf, presetzip
from hqptuner.conf.matrixpayload import parse_delete
from hqptuner.conf.matrixprofiles import MATRIX_PROFILE_DELETE
from hqptuner.conf.matrixscope import has_profile
from hqptuner.errors import HQPTunerError
from hqptuner.lanes import archivesource, presetfields, settle
from hqptuner.lanes.http import devices, macbatch
from hqptuner.lanes.http.readback import (
    Diff,
    FormRun,
    PassVerdict,
    ReplacedDevice,
    Submitted,
    UnfixableDevice,
    WriteForm,
    verified_keys,
)

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.core.manager import ConnectionManager

log = logging.getLogger(__name__)

RECONNECT_FAST = 1.0
_PERSIST_RETRIES = 2  # corrective re-applies before giving up on a fixable divergence

# Fields HQPTuner pins on every config write so the friendly-rate UI holds: the
# per-family Rate dropdown sets a ceiling (defaults_samplerate/defaults_bitrate)
# and the engine follows the source's 44.1/48 base — which requires auto_family
# on and the fixed sample/bit rate left on Auto. Not exposed in the UI.
FORCED_CONFIG = {"auto_family": "1", "samplerate": "0", "bitrate": "0"}


class RestoreOutcome(Enum):
    """What a persistent (restore-lane) apply came back with."""

    NOT_SUBMITTED = "not_submitted"  # never got a write through, or the edit could not be built
    APPLIED = "applied"  # converged: the running config now reflects the intended fields
    UNCONVERGED = "unconverged"  # submitted, but the running config never matched after the retries
    UNAVAILABLE = "unavailable"  # submitted, unconverged, and unfixable (an endpoint is gone)


class RestoreWriteFailedError(HQPTunerError):
    """No restore pass got a write through to the daemon: every one died on the wire."""

    code = "daemon_write_failed"

    def __init__(self, *, passes: int) -> None:
        """Render the wording naming how many passes were tried."""
        super().__init__(
            f"Could not reach HQPlayer to restore your settings after {passes} attempts. "
            "Check that HQPlayer is running, then try again."
        )


class RestoreRefusedAfterAnswerError(HQPTunerError):
    """The daemon answered a request of this apply normally, then refused the next: it is restarting."""

    code = "daemon_write_failed"

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__(
            "HQPlayer stopped accepting requests partway through applying the settings, as it does while it "
            "restarts. Check that HQPlayer is running, then apply again."
        )


@dataclass(frozen=True)
class RestoreDeclined:
    """A lane that was never usable for this apply: no client, or a credential already refused. Fields are wire keys."""

    error: str
    code: str

    @property
    def outcome(self) -> RestoreOutcome:
        """The verdict as one enum."""
        return RestoreOutcome.NOT_SUBMITTED


@dataclass(frozen=True)
class RestoreConverged:
    """A running config that reflects every field this apply wrote, after ``attempts`` passes. Fields are wire keys.

    ``replaced`` are the output devices a Mac daemon put another in place of, because its page does not list them.
    ``saved_profile`` is the staged profile save as a Mac daemon took it, uploaded filters by the names it gave them.
    """

    attempts: int
    active: str | None
    replaced: list[ReplacedDevice] = field(default_factory=list)
    saved_profile: str | None = None
    applied: Literal[True] = field(default=True, init=False)

    @property
    def outcome(self) -> RestoreOutcome:
        """The verdict as one enum."""
        return RestoreOutcome.APPLIED


@dataclass(frozen=True)
class RestoreUnconverged:
    """A running config that never matched after the retries; ``diff`` says what diverged. Fields are wire keys."""

    diff: Diff
    reason: Literal[RestoreOutcome.UNCONVERGED] = field(default=RestoreOutcome.UNCONVERGED, init=False)

    @property
    def outcome(self) -> RestoreOutcome:
        """The verdict as one enum."""
        return RestoreOutcome.UNCONVERGED


@dataclass(frozen=True)
class RestoreUnavailable:
    """A divergence made final by an endpoint that is gone, named in ``unfixable``. Fields are wire keys."""

    diff: Diff
    unfixable: dict[str, UnfixableDevice]
    reason: Literal[RestoreOutcome.UNAVAILABLE] = field(default=RestoreOutcome.UNAVAILABLE, init=False)

    @property
    def outcome(self) -> RestoreOutcome:
        """The verdict as one enum."""
        return RestoreOutcome.UNAVAILABLE


RestoreResult = RestoreDeclined | RestoreConverged | RestoreUnconverged | RestoreUnavailable


async def apply(
    mgr: ConnectionManager, edits: dict[str, str], *, switch: str | None = None, carried: dict[str, bytes] | None = None
) -> RestoreResult:
    """Apply ``edits`` to the running config via POST /restore, then verify and self-correct.

    ``switch`` is the preset an apply just switched to: empty for an unload, None for no switch. A load wrote the
    apply's safety copy before its own restore, so its passes write none; an unload restores nothing, so the first pass
    writes the copy. After a switch the restart dropped the live matrix profile (the daemon persists the selection
    nowhere, readme §1.12), and the cached state still names the OLD preset's profile — adopting it would install that
    profile into the preset just switched to.

    On a Mac daemon, which serves no ``/restore``, the edits go through the whole ``/config`` and ``/matrix`` forms
    instead (``macbatch``), each with passes of its own, and an output device its page does not list is applied as the
    one HQPlayer put in its place.

    Each pass: fetch a fresh settings archive, build a restore archive whose working config is the running config with
    edits applied (plus the forced auto-family fields), restore, and read the running config back. Converged → done.
    Diverged but correctable → retry. Diverged on an output device the daemon no longer offers (endpoint gone)
    → unfixable: surface and stop, since no restart conjures absent hardware.

    Raises ``RestoreRefusedAfterAnswerError`` when the daemon refuses a request after answering one of this apply.
    Raises ``HttpLaneDeclinedError`` when the lane is not usable, settled before the first pass: every pass opens with
    ``await_http_ready``, which polls to the alarm deadline, so a daemon that has already refused us would cost three
    deadlines to say what the poll loop established long ago. Raises ``RestoreWriteFailedError`` when no pass got a
    write through at all, and ``GroundingError`` for an edit that cannot be built against the running config.
    """
    declined = httpauth.decline_error(mgr)
    if declined is not None:
        raise declined
    on_mac = archivesource.is_mac(mgr.readings.info)
    lane = Lane(mgr, copied=bool(switch), several=on_mac)
    carried = mgr.presetops.parked_filter_members() if carried is None else carried
    # the restore restarts the daemon onto the config it carries, and a live edit
    # never reached that file — so the running values for those settings ride
    # along (store as fallback), under the staged edits, which win (presetfields)
    live = presetfields.carried_live_fields(mgr)
    # the listener's profile: a write brings the daemon back on <matrix>, which has to become
    # that profile's, unless a preset switch dropped it (profiles do not follow across presets)
    active_profile = "" if switch is not None else _active_profile(mgr, edits)
    if on_mac:
        asked = macbatch.Asked(edits, live, FORCED_CONFIG, active_profile, macbatch.by_path(mgr, carried))
        ran = await macbatch.MacBatch(asked, lane.passes).run()
    else:
        ran = await lane.passes(_Restore({**live, **edits, **FORCED_CONFIG}, active_profile, carried))
    return outcome_of(mgr, ran)


class Lane:
    """What every pass of one apply shares, whichever form it sends: the safety copy, and what the daemon answered."""

    def __init__(self, mgr: ConnectionManager, *, copied: bool, several: bool) -> None:
        """Note where the credentials stand before the apply.

        ``copied`` says its safety copy is already written, and ``several`` that more than one form may be sent.
        """
        self._mgr = mgr
        self._answered = mgr.require_http().answered
        self._accepted = mgr.readings.credentials_ok
        self._copied = copied
        self._several = several

    async def passes(self, form: WriteForm) -> FormRun:
        """Drive ``form`` until it converges, its divergence is final or the retries run out, then wait for the daemon.

        No verdict means every pass died on the wire.
        """
        mgr = self._mgr
        # taken before the first pass, not inside it: a pass refused with 503 and the
        # next one adopted are one restore the caller has to outlast
        mark = settle.mark_connect(mgr)
        ran = FormRun(None, 0)
        attempt, left = 0, _PERSIST_RETRIES + 1
        while left:
            attempt, left = attempt + 1, left - 1
            # a preset switch (or a prior attempt) just restarted the daemon and the
            # active label flips before the restart finishes — wait for the HTTP lane
            # to actually serve before writing, rather than racing it
            await settle.await_http_ready(mgr)
            try:
                sent = await self._submit(form, mark)
            except httpauth.AuthRefused as exc:
                self._refused(exc)
                raise
            except httpx.HTTPError as exc:
                # the daemon dropped mid-write: transient, so the next pass retries.
                # A pass that dies must not erase the divergence an earlier one found:
                # a daemon that accepts the restore and then dies is unconverged.
                log.warning("restore pass %d dropped mid-write: %s", attempt, exc)
                await mgr.clock.sleep(RECONNECT_FAST)
                continue
            verdict = await _judge(mgr, sent, form, attempt)
            ran = FormRun(verdict, attempt)
            if verdict.final:
                break
            left += verdict.advanced
        if ran.verdict is not None and ran.verdict.posted and (ran.verdict.final or self._several):
            # the restore restarted the daemon and `verify` proves only that the 8088 lane
            # serves the new config; the 4321 control connection is still the dead one, so wait
            # for the reconnect before answering the user or sending the next form
            await settle.await_ready(mgr, mark)
        return ran

    async def _submit(self, form: WriteForm, mark: settle.Mark | None) -> Submitted:
        """Fetch the settings archive, keep the apply's one safety copy of it, and send the form built on it."""
        backup = await archivesource.settings_archive(self._mgr)
        # survives a crash mid-apply; the first backup that arrives is the state before any restore
        self._copied = self._mgr.presetops.persist_backup_for_restore(backup, held=self._copied)
        return await form.submit(self._mgr, backup, mark=mark)

    def _refused(self, exc: httpauth.AuthRefused) -> None:
        """Raise what a refused request means for the apply, recording it where it is a verdict on the password."""
        http, readings = self._mgr.require_http(), self._mgr.readings
        if http.answered > self._answered:
            # the daemon answered this apply normally and then refused: it is restarting, which says
            # nothing about the password, so the verdict the 401 recorded, on the client and in the readings
            # a refresh copied it into, is taken back
            http.retract_refusal()
            readings.credentials_ok = self._accepted
            raise RestoreRefusedAfterAnswerError from exc
        # Terminal, not retryable: two more passes cannot turn a refused
        # password into an accepted one. Reached only when the refusal began
        # inside the window between two polls; recorded here, so the guard
        # above answers for it from now on, and its refusal is this one's.
        readings.credentials_ok = False
        declined = httpauth.decline_error(self._mgr)
        if declined is not None:
            raise declined from exc


def outcome_of(mgr: ConnectionManager, ran: FormRun) -> RestoreResult:
    """Answer for the passes that ran: the last judged one decides, and none judged means none got through."""
    verdict = ran.verdict
    if verdict is None:
        raise RestoreWriteFailedError(passes=_PERSIST_RETRIES + 1)
    if not verdict.diff:
        return RestoreConverged(ran.attempts, mgr.readings.active_config, verdict.replaced, ran.saved_profile)
    if not verdict.unfixable:
        return RestoreUnconverged(verdict.diff)
    return RestoreUnavailable(verdict.diff, verdict.unfixable)


def _active_profile(mgr: ConnectionManager, edits: dict[str, str]) -> str:
    """Return the matrix profile this apply should install as the live matrix.

    Empty for the default matrix, and empty too when this batch deletes the
    profile that is active — a matrix about to be removed is not one to adopt.
    """
    name = (mgr.readings.state or {}).get("matrix_profile", "")
    if not name or MATRIX_PROFILE_DELETE not in edits:
        return name
    return "" if parse_delete(edits[MATRIX_PROFILE_DELETE])[0] == name else name


async def _judge(mgr: ConnectionManager, sent: Submitted, form: WriteForm, attempt: int) -> PassVerdict:
    """Read the running config back after one pass and say how it differs from what the pass intended."""
    # both sides of the persistent apply, recorded whether or not it converged: a
    # pass that converges on every key it verified can still have carried the wrong
    # startup volume, and the prose warning below only fires when it does not
    voltrace.observe(mgr, "apply_intended", voltrace.subset(sent.intended))
    xml = await verify(mgr, sent, form)
    realized = sent.read(xml) if xml else {}
    voltrace.observe(mgr, "apply_realized", voltrace.subset(realized))
    verdict = await form.judge(mgr, sent, xml)
    if verdict.diff:
        # the diff is the whole diagnosis of an unconverged apply, and the UI has room
        # for field names but not for want/got pairs — so it goes to the log too
        log.warning("apply pass %d did not converge: %s", attempt, verdict.diff)
    return verdict


class _Restore(WriteForm):
    """What every pass of a restore writes: the merged fields, the matrix profile to install, the parked uploads."""

    def __init__(self, merged: dict[str, str], active_profile: str, carried: dict[str, bytes]) -> None:
        """Take what the apply fixed before its first pass."""
        self._merged = merged
        self._active_profile = active_profile
        self._carried = carried

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Restore ``backup`` with the merged fields written into its working config."""
        intended = await self._restore_once(mgr, backup, mark=mark)
        return Submitted(intended, verified_keys(self._merged, intended))

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether everything the restore carried is in the config read back."""
        return sent.landed(sent.read(xml))

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Say what the config read back lacks, and which of it no further restore can change."""
        verdict = sent.verdict(xml)
        return replace(verdict, unfixable=await devices.unfixable(mgr, verdict.diff))

    async def _restore_once(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> dict[str, str]:
        """Build a restore archive from ``backup``, push it, and return the intended config it should produce.

        The archive's working config is the running config ⊕ edits. ``mark`` is the caller's connect mark.

        Raises GroundingError (bad edit, or an unusable backup) or httpx.HTTPError (daemon dropped mid-write).
        """
        # a profile the daemon holds in memory only is live but absent from the file:
        # there is no stored matrix to adopt, so the live one is left as it is
        running = presetzip.snapshot_member(backup, None, mgr.readings.active_config)
        adopt = self._active_profile if self._active_profile and has_profile(running, self._active_profile) else None
        # parked filter uploads ride the same restore (data/<name> members land in
        # the daemon's home dir, where staged process paths resolve)
        restore_zip, intended_xml = presetzip.restore_zip_from_running(
            backup,
            self._merged,
            presetzip.ApplyContext(
                active=mgr.readings.active_config,
                matrix_profile=adopt,
                audit=mgr.audit,
                extra_members=self._carried,
            ),
        )
        # under auto-save the daemon's data/cfgs mirror is only ever refreshed by a
        # restore that is happening anyway — this one qualifies
        mirror = presetfields.autosave_mirror(mgr, intended_xml)
        if mirror:
            restore_zip = engineconf.rewrite_zip(restore_zip, mirror)
        await settle.restore(mgr, restore_zip, mark=mark, scope="system")
        return presetconf.read_config(intended_xml)


async def verify(mgr: ConnectionManager, sent: Submitted, form: WriteForm) -> bytes:
    """Poll a fresh settings archive until the running config reflects this apply's intended fields, or time runs out.

    ``form`` says when they are there, and the deadline is the alarm deadline.
    Returns the last realized config (the backup's base hqplayerd.xml, empty when none was read) so the caller can diff
    it: the unconverged read is the diff, so it is kept even when the poll gives up.
    """
    realized = b""

    async def probe() -> bool:
        nonlocal realized
        fresh = await settle.fresh_backup(mgr)
        xml = b""
        if fresh is not None:
            with contextlib.suppress(engineconf.UnreadableArchiveError):
                xml = engineconf.base_config_xml(fresh, mgr.readings.active_config)
        if not xml:
            return False
        mgr.readings.file_config = presetconf.read_config(xml)  # fresh file truth for the lossy-form fields
        realized = xml
        return await form.settled(mgr, sent, xml)

    if sent.posted:
        # the restore just restarted the daemon: nothing has landed yet, so spend the
        # first interval waiting rather than on a read that cannot succeed
        await mgr.clock.sleep(RECONNECT_FAST)
    await settle.poll_until(mgr, probe, interval=RECONNECT_FAST)
    return realized
