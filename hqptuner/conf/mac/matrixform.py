"""The Mac daemon's ``/matrix`` form: its controls, and what a staged matrix change makes of them.

A Mac daemon takes matrix settings as one whole multipart ``POST /matrix`` (docs/protocol.md §3.6). The controls are
read and written as on its ``/config`` form (``macform``); what is this page's own is the names its fields carry, the
pipeline table spread over five controls a row, and the file inputs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.mac import macform
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.conf.presetconf import MATRIX_PAGE_NAME

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from hqptuner.conf.mac.macform import PageControl

#: One pipeline row, by the columns of the table: ``source``, ``gain``, ``gainunit``, ``mixdown`` and ``process``.
Row = dict[str, str]

RINGLIMIT = "matrix_ringlimit"
_COLUMNS = ("source", "gain", "gainunit", "mixdown", "process")
_FILE = "file"
#: What the page sends for no pre-ringing limit, which a staged clear leaves empty.
_NO_LIMIT = "-1"


def is_matrix_field(field: str) -> bool:
    """Whether a staged field is one the ``/matrix`` page carries."""
    return field == MATRIX_PIPELINES or field in MATRIX_PAGE_NAME


@dataclass(frozen=True)
class MatrixPage:
    """The ``/matrix`` form as the page renders it: its value controls, and the names of its file inputs."""

    controls: dict[str, PageControl]
    file_inputs: tuple[str, ...]

    def rows(self) -> list[Row]:
        """Return the pipeline table the page shows, one entry a row."""
        rows: list[Row] = []
        while f"process_{len(rows)}" in self.controls:
            at = len(rows)
            rows.append({column: self._sends(f"{column}_{at}") for column in _COLUMNS})
        return rows

    def _sends(self, name: str) -> str:
        control = self.controls.get(name)
        return "" if control is None else control.sends


def parse_page(html: str) -> MatrixPage:
    """Return the ``/matrix`` form on ``html``."""
    controls = macform.page_controls(html)
    files = tuple(name for name, control in controls.items() if control.kind == _FILE)
    return MatrixPage({name: control for name, control in controls.items() if name not in files}, files)


def dump_rows(rows: Iterable[Row]) -> str:
    """Return a table as the JSON it is staged and read back in (``matrixconf.read_pipelines``)."""
    return json.dumps(list(rows), sort_keys=True, separators=(",", ":"))


def names_any(rows: Iterable[Row], paths: Iterable[str]) -> bool:
    """Whether a stage of any row's process chain is one of ``paths``."""
    wanted = set(paths)
    return any(stage in wanted for row in rows for stage in row["process"].split(","))


@dataclass(frozen=True)
class Filled:
    """One page filled in: the values it is posted with, by staged field name, and the table.

    ``unsent`` are the staged fields the form cannot say.
    """

    values: dict[str, str]
    rows: list[Row]
    unsent: frozenset[str]

    def body(self, page: MatrixPage) -> dict[str, str]:
        """Return the whole form as a browser submits it; a control with no value of its own keeps what it renders."""
        values = {MATRIX_PAGE_NAME[name]: value for name, value in self.values.items()}
        for at, row in enumerate(self.rows):
            values |= {f"{column}_{at}": row[column] for column in _COLUMNS}
        return macform.body(page.controls, values)


@dataclass(frozen=True)
class Source:
    """What every matrix form of one apply is filled from: the running values and rows, and the staged edits on top.

    ``fields`` and ``table`` are the staged edits, the pipeline table (None when not staged) apart from the rest.
    ``placeholders`` are the paths parked uploads go by, which name no file the daemon has.
    """

    running: dict[str, str]
    rows: list[Row]
    fields: dict[str, str]
    table: list[Row] | None
    placeholders: frozenset[str]

    def fill(self, page: MatrixPage) -> Filled:
        """Fill ``page`` in: the file's values, the staged edits, and what the page renders for anything neither has."""
        values = {**self.running, **self.fields}
        if values.get(RINGLIMIT) == "":
            values[RINGLIMIT] = _NO_LIMIT
        unsent = {name for name in self.fields if MATRIX_PAGE_NAME[name] not in page.controls}
        table = self._sendable()
        if self.table is not None and table is None:
            unsent.add(MATRIX_PIPELINES)
        shown = page.rows()
        return Filled(values, (table or self.rows or shown)[: len(shown)], frozenset(unsent))

    def _sendable(self) -> list[Row] | None:
        """Return the staged table, or None when none is staged or the form cannot say it."""
        if self.table is None or names_any(self.table, self.placeholders):
            return None
        return self.table


def source_of(xml: bytes, edits: Mapping[str, str], verbs: Mapping[str, str], placeholders: Iterable[str]) -> Source:
    """Return what an apply of ``edits`` over the running config ``xml`` fills its matrix forms from.

    ``verbs`` are the staged profile save and delete, checked here with the edits: ``GroundingError`` for either.
    """
    running = presetconf.read_config(xml)
    # through the file's own writer, which refuses what it cannot write and gives every row all of its columns
    edited = presetconf.read_config(presetconf.apply_edits(xml, {**edits, **verbs}))
    return Source(
        running={name: value for name, value in running.items() if name in MATRIX_PAGE_NAME},
        rows=json.loads(running.get(MATRIX_PIPELINES, "[]")),
        fields={name: value for name, value in edits.items() if name != MATRIX_PIPELINES},
        table=json.loads(edited[MATRIX_PIPELINES]) if MATRIX_PIPELINES in edits else None,
        placeholders=frozenset(placeholders),
    )


def _unlimited(value: str | None) -> bool:
    return not value or value.startswith("-")


def same(page: MatrixPage, name: str, want: str | None, got: str | None) -> bool:
    """Whether a staged field's value read back says what was wanted, in the terms of its control on ``page``."""
    if (want or "") == (got or ""):
        return True
    if name == RINGLIMIT and _unlimited(want):
        return _unlimited(got)
    return name in MATRIX_PAGE_NAME and macform.same(page.controls, MATRIX_PAGE_NAME[name], want, got)
