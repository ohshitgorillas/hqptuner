"""A whole config XML made the running one on a Mac daemon, through its forms: what ``POST /restore`` does elsewhere.

The forms are the ones a staged apply sends (``macconfig``), filled from the config that is sent and not from the one
that is running. Nothing here knows where that config came from.
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from typing import TYPE_CHECKING, override

from hqptuner.conf import httpauth
from hqptuner.conf.mac import macform, matrixform, matrixrows, outputdevice
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.lanes.http import devices, restore
from hqptuner.lanes.http.macconfig import MacForm, device_name, running_config
from hqptuner.lanes.http.macmatrix import MatrixForm
from hqptuner.lanes.http.readback import FormRun, PassVerdict, Submitted

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Callable, Collection

    from hqptuner.conf.httpforms import ConfigForm
    from hqptuner.conf.mac.matrixform import MatrixPage
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes import settle
    from hqptuner.lanes.http.readback import Diff


def _boxes(form: ConfigForm) -> set[str]:
    return {control["name"] or "" for control in form["fields"] if control["type"] == macform.CHECKBOX}


class LoadForm(MacForm):
    """The ``/config`` half of a whole config.

    It answers for every field the config holds, but for those nothing plays through (``macform.idle_fields``). An
    output device goes by its name: it is posted by the value the page lists that name under, and where the page lists
    it nowhere the load takes the device HQPlayer ends up on and names both, as an apply does.
    """

    def __init__(self, xml: bytes, posting: Callable[[], None]) -> None:
        """Take the config to send, and what to call right before each post."""
        super().__init__({}, {}, posting)
        self._xml = xml

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the config as the whole form, a box it says nothing about switched off."""
        if not self._edits:
            form = await mgr.require_http().get_config()
            self._edits = self._merged = macform.whole_config(self._xml, _boxes(form))
            self._find_devices(form)
        sent = await super().submit(mgr, backup, mark=mark)
        return replace(sent, keys=sent.keys - macform.idle_fields(sent.intended))

    def _find_devices(self, form: ConfigForm) -> None:
        """Hold each device the config plays through as it names it, and post the value ``form`` lists it under."""
        for field in macform.played_devices(self._edits):
            identity, saved = outputdevice.read_identity(self._xml, field), self._edits.get(field, "")
            name = device_name(form, field, saved, identity)
            if not name:
                continue
            listed = outputdevice.listed_value(identity, saved, devices.labels(form, field) or {})
            self._devices[field] = devices.WantedDevice(identity, name)
            self._edits[field] = saved if listed is None else listed
            self._unlisted |= {field} if listed is None else set()

    @override
    def _record_devices(self, mgr: ConnectionManager, xml: bytes, lost: Collection[str], *, applied: bool) -> None:
        """Record the devices played through, and once the load landed those of the backend the config leaves idle.

        The record is kept by page field, so an idle one would go on holding the device of the config before this one.
        The daemon may have dropped or replaced the idle device too, and the config is to go on naming its own.
        """
        super()._record_devices(mgr, xml, lost, applied=applied)
        if not applied:
            return
        for field in set(outputdevice.FIELDS) - self._devices.keys():
            in_use = outputdevice.read_identity(xml, field)
            own = outputdevice.read_identity(self._xml, field) if in_use else {}
            mgr.presetops.devices.record(field, preferred=own or in_use, in_use=in_use)


class MatrixLoad(MatrixForm):
    """The ``/matrix`` half of a whole config, posted only where the config file holds another matrix.

    It answers for the rows that play, up to the config's own ``pipelines``. A page with fewer rows than that could only
    cut the table short, so nothing is posted then.
    """

    def __init__(self, xml: bytes) -> None:
        """Take the config whose matrix is to run."""
        source, self._count = matrixform.whole_matrix(xml)
        super().__init__(source)
        self._wanted_fields = {**source.fields, MATRIX_PIPELINES: matrixrows.dump(source.table or [])}
        self._tried = False
        #: What the config file was last known to lack: all of it until the page was read.
        self.missing: Diff = {name: {"want": value, "got": None} for name, value in self._wanted_fields.items()}

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the matrix as the whole form, unless the file has it or the page cannot say it."""
        page = await mgr.require_http().matrix_page()
        same = partial(self._same, page)
        if not self._tried:
            wanted = Submitted(self._wanted_fields, set(self._wanted_fields), same=same, posted=False)
            self.missing = wanted.diff(wanted.read(running_config(backup)))
            if not self.missing:
                return wanted
            if len(page.rows()) < self._count:
                return replace(wanted, unsent=frozenset(self._wanted_fields))
        self._tried = True
        return replace(await super().submit(mgr, backup, mark=mark), same=same)

    def _same(self, page: MatrixPage, name: str, want: str | None, got: str | None) -> bool:
        """Whether a value read back says what was wanted, the table as far as it plays."""
        if name != MATRIX_PIPELINES:
            return matrixform.same(page, name, want, got)
        tables = matrixrows.load(want), matrixrows.load(got)
        return matrixrows.same_rows(*tables, min(self._count, max(map(len, tables))))


def _both(config: FormRun, matrix: FormRun, missing: Diff) -> FormRun:
    """Answer for both forms at once, ``missing`` being what the matrix form left when none of its passes got through.

    The ``/config`` half has landed, so what is left to say is what the matrix half lacks.
    """
    verdict = matrix.verdict or PassVerdict(missing, {}, repeatable=False, posted=False)
    replaced = [] if config.verdict is None else config.verdict.replaced
    return FormRun(replace(verdict, replaced=replaced), max(config.attempts, matrix.attempts))


async def send_config(mgr: ConnectionManager, xml: bytes, *, posting: Callable[[], None]) -> restore.RestoreResult:
    """Make ``xml`` the running config of a Mac daemon, then verify and self-correct as ``restore.apply`` does.

    ``/matrix`` goes second and only once ``/config`` landed, because ``pipelines`` decides how many rows its page has.

    Nothing is taken over from the running config but what ``xml`` leaves unsaid, and nothing is pinned: the config is
    sent as it was saved. ``posting`` is called right before each ``/config`` post. The caller has written the safety
    copy. Raises as ``restore.apply`` does.
    """
    declined = httpauth.decline_error(mgr)
    if declined is not None:
        raise declined
    lane = restore.Lane(mgr, copied=True, several=True)
    matrix = MatrixLoad(xml)
    config = await lane.passes(LoadForm(xml, posting))
    if config.verdict is None or config.verdict.diff:
        return restore.outcome_of(mgr, config)
    ran = await lane.passes(matrix)
    return restore.outcome_of(mgr, _both(config, ran, matrix.missing))
