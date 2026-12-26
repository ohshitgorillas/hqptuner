"""Persistent config write lane (HTTP 8088) — a self-contained lane with its own retry/verify loop.

The lane writes by **restore**, not by form POST: build an archive whose working
``hqplayerd.xml`` is the running config with the staged edits applied, push it to
``POST /restore`` (scope=system), and let the daemon self-restart. That is the
only route that can express settings the daemon's own ``/config`` form renders
lossily (``volume_fixed``'s 0/1/2 domain behind a bare checkbox).

Every apply is incremental against the RUNNING config, never a rebuild from the
active preset's snapshot: a rebuild resets every field the user did not stage in
that particular apply, so sequential applies clobber each other. See
``presetzip.restore_zip_from_running``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Literal

import httpx

from hqptuner import voltrace
from hqptuner.conf import engineconf, httpauth, presetconf, presetzip
from hqptuner.conf.mac import macform
from hqptuner.conf.matrixpayload import parse_delete
from hqptuner.conf.matrixprofiles import MATRIX_PROFILE_DELETE
from hqptuner.conf.matrixscope import has_profile
from hqptuner.errors import HQPTunerError
from hqptuner.lanes import archivesource, presetfields, settle
from hqptuner.lanes.http import macconfig
from hqptuner.lanes.http.readback import Diff, PassVerdict, Submitted, UnfixableDevice, verified_keys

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
    """A running config that reflects every field this apply wrote, after ``attempts`` passes. Fields are wire keys."""

    attempts: int
    active: str | None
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

    On a Mac daemon, which serves no ``/restore``, each pass posts the whole ``/config`` form instead (``macconfig``).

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
    http = mgr.require_http()
    answered, accepted = http.answered, mgr.readings.credentials_ok
    # taken before the first pass, not inside it: a pass refused with 503 and the
    # next one adopted are one restore the caller has to outlast
    mark = settle.mark_connect(mgr)
    write = _plan(mgr, edits, switch, carried)
    copied = bool(switch)
    verdict: PassVerdict | None = None
    attempts = 0
    for attempt in range(1, _PERSIST_RETRIES + 2):
        # a preset switch (or a prior attempt) just restarted the daemon and the
        # active label flips before the restart finishes — wait for the HTTP lane
        # to actually serve before writing, rather than racing it
        await settle.await_http_ready(mgr)
        try:
            backup = await archivesource.settings_archive(mgr)
            # survives a crash mid-apply; the first backup that arrives is the state before any restore
            copied = mgr.presetops.persist_backup_for_restore(backup, held=copied)
            sent = await _submit(mgr, backup, write, mark=mark)
        except httpauth.AuthRefused as exc:
            if http.answered > answered:
                # the daemon answered this apply normally and then refused: it is restarting, which says
                # nothing about the password, so the verdict the 401 recorded, on the client and in the readings
                # a refresh copied it into, is taken back
                http.retract_refusal()
                mgr.readings.credentials_ok = accepted
                raise RestoreRefusedAfterAnswerError from exc
            # Terminal, not retryable: two more passes cannot turn a refused
            # password into an accepted one. Reached only when the refusal began
            # inside the window between two polls; recorded here, so the guard
            # above answers for it from now on, and its refusal is this one's.
            mgr.readings.credentials_ok = False
            declined = httpauth.decline_error(mgr)
            if declined is not None:
                raise declined from exc
            raise
        except httpx.HTTPError as exc:
            # the daemon dropped mid-write: transient, so the next pass retries.
            # A pass that dies must not erase the divergence an earlier one found:
            # a daemon that accepts the restore and then dies is unconverged.
            log.warning("restore pass %d dropped mid-write: %s", attempt, exc)
            await mgr.clock.sleep(RECONNECT_FAST)
            continue
        verdict, attempts = await _judge(mgr, sent, attempt), attempt
        if verdict.final:
            break
    return await _outcome(mgr, mark, verdict, attempts)


async def _outcome(
    mgr: ConnectionManager, mark: settle.Mark | None, verdict: PassVerdict | None, attempts: int
) -> RestoreResult:
    """Answer for the passes that ran: the last judged one decides, and none judged means none got through."""
    if verdict is None:
        raise RestoreWriteFailedError(passes=_PERSIST_RETRIES + 1)
    if verdict.final and verdict.posted:
        # the restore restarted the daemon and `verify` proves only that the
        # 8088 lane serves the new config; the 4321 control connection is still
        # the dead one, so wait for the reconnect before answering the user
        await settle.await_ready(mgr, mark)
    if not verdict.diff:
        return RestoreConverged(attempts, mgr.readings.active_config)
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


async def _judge(mgr: ConnectionManager, sent: Submitted, attempt: int) -> PassVerdict:
    """Read the running config back after one pass and say how it differs from what the pass intended."""
    # both sides of the persistent apply, recorded whether or not it converged: a
    # pass that converges on every key it verified can still have carried the wrong
    # startup volume, and the prose warning below only fires when it does not
    voltrace.observe(mgr, "apply_intended", voltrace.subset(sent.intended))
    realized = await verify(mgr, sent)
    voltrace.observe(mgr, "apply_realized", voltrace.subset(realized))
    diff = sent.diff(realized)
    if not diff:
        return PassVerdict(diff, {}, repeatable=False, posted=sent.posted)
    # the diff is the whole diagnosis of an unconverged apply, and the UI has room
    # for field names but not for want/got pairs — so it goes to the log too
    log.warning("apply pass %d did not converge: %s", attempt, diff)
    gone = await _unfixable_devices(mgr, diff)
    return PassVerdict(diff, gone, repeatable=sent.repeatable(diff), posted=sent.posted)


@dataclass(frozen=True)
class _Write:
    """What every pass of one apply writes: the merged fields, the matrix profile to install, the parked uploads.

    ``form`` is the route on a Mac daemon, which takes the merged fields alone; None on every other.
    """

    merged: dict[str, str]
    active_profile: str
    carried: dict[str, bytes]
    form: macconfig.MacForm | None


def _plan(
    mgr: ConnectionManager, edits: dict[str, str], switch: str | None, carried: dict[str, bytes] | None
) -> _Write:
    """Return what every pass of an apply writes; ``switch`` and ``carried`` are ``apply``'s."""
    # the restore restarts the daemon onto the config it carries, and a live edit
    # never reached that file — so the running values for those settings ride
    # along (store as fallback), under the staged edits, which win (presetfields)
    merged = {**presetfields.carried_live_fields(mgr), **edits, **FORCED_CONFIG}
    # the profile the listener is on: the restart comes up on <matrix>, so that
    # profile's matrix is what <matrix> has to become — unless a preset switch
    # already dropped it (profiles do not follow the listener across presets)
    active_profile = "" if switch is not None else _active_profile(mgr, edits)
    carried = mgr.presetops.parked_filter_members() if carried is None else carried
    form = macconfig.MacForm(edits, merged) if archivesource.is_mac(mgr.readings.info) else None
    return _Write(merged, active_profile, carried, form)


async def _submit(mgr: ConnectionManager, backup: bytes, write: _Write, *, mark: settle.Mark | None) -> Submitted:
    """Send one pass over the route this daemon takes: the whole ``/config`` form on a Mac, else a restore."""
    if write.form is not None:
        return await write.form.submit(mgr, backup, mark=mark)
    intended = await _restore_once(mgr, backup, write, mark=mark)
    return Submitted(intended, verified_keys(write.merged, intended))


async def _restore_once(
    mgr: ConnectionManager, backup: bytes, write: _Write, *, mark: settle.Mark | None
) -> dict[str, str]:
    """Build a restore archive from ``backup``, push it, and return the intended config it should produce.

    The archive's working config is the running config ⊕ edits. ``mark`` is the caller's connect mark.

    Raises GroundingError (bad edit, or an unusable backup) or httpx.HTTPError (daemon dropped mid-write).
    """
    # a profile the daemon holds in memory only is live but absent from the file:
    # there is no stored matrix to adopt, so the live one is left as it is
    running = presetzip.snapshot_member(backup, None, mgr.readings.active_config)
    adopt = write.active_profile if write.active_profile and has_profile(running, write.active_profile) else None
    # parked filter uploads ride the same restore (data/<name> members land in
    # the daemon's home dir, where staged process paths resolve)
    restore_zip, intended_xml = presetzip.restore_zip_from_running(
        backup,
        write.merged,
        presetzip.ApplyContext(
            active=mgr.readings.active_config,
            matrix_profile=adopt,
            audit=mgr.audit,
            extra_members=write.carried,
        ),
    )
    # under auto-save the daemon's data/cfgs mirror is only ever refreshed by a
    # restore that is happening anyway — this one qualifies
    mirror = presetfields.autosave_mirror(mgr, intended_xml)
    if mirror:
        restore_zip = engineconf.rewrite_zip(restore_zip, mirror)
    await settle.restore(mgr, restore_zip, mark=mark, scope="system")
    return presetconf.read_config(intended_xml)


async def verify(mgr: ConnectionManager, sent: Submitted) -> dict[str, str]:
    """Poll a fresh settings archive until the running config reflects this apply's intended fields, or time runs out.

    The fields polled for are the ones this apply wrote (``sent.keys``), and the deadline is the alarm deadline.
    Returns the last realized config (read from the backup's base hqplayerd.xml) so the caller can diff it — the
    unconverged read is the diff, so it is kept even when the poll gives up.
    """
    realized: dict[str, str] = {}

    async def probe() -> dict[str, str] | None:
        nonlocal realized
        fresh = await settle.fresh_backup(mgr)
        try:
            xml = None if fresh is None else engineconf.base_config_xml(fresh, mgr.readings.active_config)
        except engineconf.UnreadableArchiveError:
            xml = None
        if xml is None:
            return None
        mgr.readings.file_config = presetconf.read_config(xml)  # fresh file truth for the lossy-form fields
        realized = sent.read(xml)
        return realized if sent.landed(realized) else None

    # the restore just restarted the daemon: nothing has landed yet, so spend the
    # first interval waiting rather than on a read that cannot succeed
    await mgr.clock.sleep(RECONNECT_FAST)
    return await settle.poll_until(mgr, probe, interval=RECONNECT_FAST) or realized


def _device_options(mgr: ConnectionManager, name: str) -> set[str] | None:
    """Endpoint values the daemon offers for a device field, off the /config form snapshot; None when there is none.

    An absent form is treated as 'no evidence', never as 'gone'.
    """
    form = mgr.readings.config_form
    if form is None:
        return None
    control = next((f for f in form["fields"] if f.get("name") == name), None)
    return {o["value"] for o in (control or {}).get("options", [])}


async def _unfixable_devices(mgr: ConnectionManager, diff: Diff) -> dict[str, UnfixableDevice]:
    """Report the output devices in ``diff`` that are no longer in the daemon's endpoint list, by field.

    The target endpoint is gone, and no restart brings it back. Everything else is correctable by retry. The
    endpoint list is re-read first: the write restarted the daemon, so the snapshot predates it, and the refresh
    keeps whatever it last had when the daemon does not answer.
    """
    devices = [name for name in (presetconf.NET_DEVICE, macform.COREAUDIO_DEVICE) if name in diff]
    if not devices:
        return {}
    await mgr.refresh_http_forms()
    gone: dict[str, UnfixableDevice] = {}
    for name in devices:
        want, options = diff[name]["want"], _device_options(mgr, name)
        if options is not None and want not in options:
            gone[name] = UnfixableDevice(want, sorted(o for o in options if o))
    return gone
