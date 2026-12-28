"""The matrix half of a persistent apply on a Mac daemon: one whole multipart ``POST /matrix`` a pass.

The form is read fresh for its controls and filled from the ``Source`` the apply fixed before its first post
(``macbatch``). The daemon writes ``hqplayerd.xml`` itself, and that file read back is what proves the post.
"""

from __future__ import annotations

from dataclasses import replace
from enum import Enum
from functools import partial
from typing import TYPE_CHECKING, override

from hqptuner.conf.mac import matrixform, matrixrows
from hqptuner.conf.mac.matrixform import CORRECTED_DAC
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.lanes import settle
from hqptuner.lanes.http import macconfig
from hqptuner.lanes.http.readback import Submitted, WriteForm

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.conf.mac.matrixrows import Row
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.http.readback import PassVerdict


class _Part(Enum):
    """What one pass does for the uploads a staged table uses."""

    NONE = "none"  # none is waiting: the table goes as it is
    CLEAR = "clear"  # the rows that wait lose a stage they held before
    SEND = "send"  # the files go


class MatrixForm(WriteForm):
    """One apply's staged matrix fields, sent as the whole ``/matrix`` form.

    A whole-form post rewrites the pipeline table and the DAC corrected for whether or not they were staged, so the
    apply answers for both.

    A row that uses an uploaded filter takes up to three posts, a pass each: one without the file where the row has a
    stage to lose first, one with it, and one that puts the name the daemon gave it where the user put the upload.
    """

    def __init__(self, source: matrixform.Source) -> None:
        """Take what every pass is filled from."""
        self._source = source
        self._part = _Part.NONE
        #: Whether a pass has sent the files, so a new stage in a row that waits for one is the daemon's name for it.
        self._sent_files = False
        #: The parts done so far: each spares the retries the pass it took, once.
        self._advanced: set[_Part] = set()
        #: How many rows the page last had.
        self._shown = 0

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the filled form; nothing is posted when it can say none of the staged edits."""
        page = await mgr.require_http().matrix_page()
        source = self._source
        in_file = matrixform.read_matrix(macconfig.running_config(backup))[1]
        if self._sent_files:
            # a pass may have died after the daemon took them
            source.uploads.take(in_file)
        filled = source.fill(page)
        self._shown = len(filled.rows)
        self._part = self._next(filled, in_file)
        body = filled.body(page)
        staged = {*source.fields, *([] if source.table is None else [MATRIX_PIPELINES])}
        posted = not filled.unsent >= staged
        dac = body.get(CORRECTED_DAC, "")
        held = {MATRIX_PIPELINES: self._wanted(filled)} | ({CORRECTED_DAC: dac} if dac else {})
        sent = Submitted(
            {**held, **source.fields},
            staged | held.keys() if posted else staged,
            same=partial(matrixform.same, page),
            unsent=filled.unsent,
            once=frozenset() if page.lists(CORRECTED_DAC, dac) else frozenset({CORRECTED_DAC}),
            posted=posted,
        )
        if posted:
            self._sent_files |= self._part is _Part.SEND
            files = source.uploads.files() if self._part is _Part.SEND else {}
            await settle.submit_matrix(mgr, body, page.file_parts(files), mark=mark)
        return sent

    def _next(self, filled: matrixform.Filled, in_file: list[Row]) -> _Part:
        """Say what a pass filled in like this does for the uploads, the config file holding ``in_file``."""
        uploads = self._source.uploads
        if MATRIX_PIPELINES in filled.unsent or not uploads.waiting:
            return _Part.NONE
        return _Part.CLEAR if not self._sent_files and uploads.blocked(in_file) else _Part.SEND

    def _wanted(self, filled: matrixform.Filled) -> str:
        """Return the table a pass is to bring about: the staged one until the form can say it, else the posted one."""
        short = MATRIX_PIPELINES in filled.unsent or self._part is not _Part.NONE
        return matrixrows.dump((self._source.table or []) if short else filled.rows)

    def _did_part(self, in_file: list[Row]) -> bool:
        """Whether the config file shows this pass did what it was to do for the uploads."""
        uploads = self._source.uploads
        if self._part is _Part.CLEAR:
            return not uploads.blocked(in_file)
        uploads.take(in_file)
        return not uploads.waiting

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether the file read back holds everything this pass was to bring about."""
        if self._part is _Part.NONE:
            return sent.landed(sent.read(xml))
        done = self._did_part(matrixform.read_matrix(xml)[1])
        return done and sent.diff(sent.read(xml)).keys() <= sent.unsent | {MATRIX_PIPELINES}

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Name each staged field the file read back does not hold.

        A row the daemon gave a name that cannot be its file's took no upload, and sending the file again would
        overwrite another one, so that is final.
        """
        if self._part is _Part.NONE or not xml:
            return sent.verdict(xml)
        uploads, in_file = self._source.uploads, matrixform.read_matrix(xml)[1]
        done = self._did_part(in_file)
        if self._part is _Part.SEND and done:
            table = matrixrows.dump(uploads.rows()[: self._shown])
            sent = replace(sent, intended={**sent.intended, MATRIX_PIPELINES: table})
        elif self._part is _Part.SEND:
            uploads.refuse(in_file)
            sent = replace(sent, unsent=sent.unsent | ({MATRIX_PIPELINES} if uploads.refused else set()))
        verdict = sent.verdict(xml)
        advanced = done and not verdict.final and self._part not in self._advanced
        self._advanced |= {self._part} if advanced else set()
        return replace(verdict, advanced=advanced)
