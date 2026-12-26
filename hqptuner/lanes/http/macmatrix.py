"""The matrix half of a persistent apply on a Mac daemon: one whole multipart ``POST /matrix`` a pass.

The form is read fresh for its controls and filled from the ``Source`` the apply fixed before its first post
(``macbatch``). The daemon writes ``hqplayerd.xml`` itself, and that file read back is what proves the post.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, override

from hqptuner.conf.mac import matrixform
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.lanes import settle
from hqptuner.lanes.http.readback import Submitted, WriteForm

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.http.readback import PassVerdict


class MatrixForm(WriteForm):
    """One apply's staged matrix fields, sent as the whole ``/matrix`` form."""

    def __init__(self, source: matrixform.Source) -> None:
        """Take what every pass is filled from."""
        self._source = source

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the filled form; nothing is posted when it can say none of the staged edits."""
        page = await mgr.require_http().matrix_page()
        source = self._source
        filled = source.fill(page)
        intended = {**source.fields, MATRIX_PIPELINES: matrixform.dump_rows(filled.rows)}
        if MATRIX_PIPELINES in filled.unsent:
            intended[MATRIX_PIPELINES] = matrixform.dump_rows(source.table or [])
        keys = {*source.fields, *([] if source.table is None else [MATRIX_PIPELINES])}
        posted = not filled.unsent >= keys
        sent = Submitted(intended, keys, same=partial(matrixform.same, page), unsent=filled.unsent, posted=posted)
        if posted:
            await settle.submit_matrix(mgr, filled.body(page), page.file_inputs, mark=mark)
        return sent

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether the file read back holds everything the form could say."""
        return sent.landed(sent.read(xml))

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Name each staged field the file read back does not hold."""
        return sent.verdict(xml)
