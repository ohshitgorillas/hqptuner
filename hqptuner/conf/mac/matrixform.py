"""The Mac daemon's ``/matrix`` form: its controls, and what a staged matrix change makes of them.

A Mac daemon takes matrix settings as one whole multipart ``POST /matrix`` (docs/protocol.md §3.6). The controls are
read and written as on its ``/config`` form (``macform``); what is this page's own is the names its fields carry, the
pipeline table spread over five controls a row, and the file inputs.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.formparse import parse_matrix_form
from hqptuner.conf.mac import macform, matrixrows
from hqptuner.conf.mac.matrixrows import COLUMNS
from hqptuner.conf.mac.uploads import Uploads
from hqptuner.conf.matrixconf import MATRIX_PIPELINES, PLUGIN_MAP
from hqptuner.conf.matrixprofiles import MATRIX_PROFILES
from hqptuner.conf.presetconf import MATRIX_PAGE_NAME

if TYPE_CHECKING:
    from collections.abc import Mapping

    from hqptuner.conf.mac.macform import PageControl
    from hqptuner.conf.mac.matrixrows import Row
    from hqptuner.conf.matrixprofiles import StoredProfile

RINGLIMIT = "matrix_ringlimit"
CORRECTED_DAC = "post_correction_dac0"
_IIR2FIR = "matrix_iir2fir"
#: What a select the config file leaves out is set to (readme §1.11), where that is not empty.
_UNSET = {_IIR2FIR: "0"}
_FILE = "file"
#: What the page sends for no pre-ringing limit, which a staged clear leaves empty.
_NO_LIMIT = "-1"
#: What the page's "Active" label says when no profile plays, and when the page has no label.
_UNNAMED = frozenset({"[Default]", ""})
#: The boxes that switch a post-processing plugin on. A matrix without the plugin has it off.
_SWITCHES = [name for name, (_, attribute) in PLUGIN_MAP.items() if attribute == "enabled"]


#: One file part of a multipart post: the input's name, then the file's name, bytes and type.
FilePart = tuple[str, tuple[str, bytes, str]]
_OCTETS = "application/octet-stream"


def is_matrix_field(field: str) -> bool:
    """Whether a staged field is one the ``/matrix`` page carries."""
    return field == MATRIX_PIPELINES or field in MATRIX_PAGE_NAME


@dataclass(frozen=True)
class MatrixPage:
    """The ``/matrix`` form as the page renders it: its value controls, and the names of its file inputs.

    ``active`` is the profile whose matrix the page shows, as its "Active" label names it, and ``profiles`` the saved
    ones it lists.
    """

    controls: dict[str, PageControl]
    file_inputs: tuple[str, ...]
    active: str
    profiles: frozenset[str]

    @property
    def shows_profile(self) -> bool:
        """Whether the matrix on the page is a saved profile's, and so not the config file's own."""
        return self.active not in _UNNAMED

    def post_process(self) -> dict[str, str]:
        """Return the post-processing the page shows, by staged field name, but for a select with nothing marked."""
        shown = {name: self.controls[name] for name in PLUGIN_MAP if name in self.controls}
        return {
            name: str(int(control.checked)) if control.kind == macform.CHECKBOX else control.sends
            for name, control in shown.items()
            if control.kind != macform.SELECT or control.checked
        }

    def rows(self) -> list[Row]:
        """Return the pipeline table the page shows, one entry a row."""
        rows: list[Row] = []
        while f"process_{len(rows)}" in self.controls:
            at = len(rows)
            rows.append({column: self._sends(f"{column}_{at}") for column in COLUMNS})
        return rows

    def file_parts(self, files: Mapping[str, list[tuple[str, bytes]]]) -> list[FilePart]:
        """Return a part for each of ``files``, by file input, and an empty one for every other input."""
        return [
            (name, (filename, data, _OCTETS))
            for name in self.file_inputs
            for filename, data in files.get(name) or [("", b"")]
        ]

    def lists(self, name: str, value: str) -> bool:
        """Whether the select a staged field goes by offers ``value``."""
        control = self.controls.get(MATRIX_PAGE_NAME[name])
        return control is not None and value in control.offers

    def _sends(self, name: str) -> str:
        control = self.controls.get(name)
        return "" if control is None else control.sends


def parse_page(html: str) -> MatrixPage:
    """Return the ``/matrix`` form on ``html``."""
    page = _cached_page(html)
    return replace(page, controls=dict(page.controls))


# Read again on every pass of an apply. The dict of controls is the only part of a page that can be changed, so it is
# what each caller gets its own of. The bound covers the page before and after a few changes.
@lru_cache(maxsize=8)
def _cached_page(html: str) -> MatrixPage:
    controls = macform.page_controls(html)
    files = tuple(name for name, control in controls.items() if control.kind == _FILE)
    values = {name: control for name, control in controls.items() if name not in files}
    form = parse_matrix_form(html)
    listed = form["profiles"]["options"] if form["profiles"] else []
    return MatrixPage(values, files, form["active"], frozenset(option["value"] for option in listed) - {""})


@dataclass(frozen=True)
class Filled:
    """One page filled in: the values it is posted with, by staged field name, and the table.

    ``unsent`` are the staged fields the form cannot say.
    """

    values: dict[str, str]
    rows: list[Row]
    unsent: frozenset[str]

    def body(self, page: MatrixPage, profile: str = "") -> dict[str, str]:
        """Return the whole form as a browser submits it; a control with no value of its own keeps what it renders.

        ``profile`` is the name a profile verb is for.
        """
        values = {MATRIX_PAGE_NAME[name]: value for name, value in self.values.items()} | {"profile": profile}
        for at, row in enumerate(self.rows):
            values |= {f"{column}_{at}": row[column] for column in COLUMNS}
        return macform.body(page.controls, values)


@dataclass(frozen=True)
class Running:
    """The matrix an apply starts from: its values by staged field name, and its rows.

    ``whole`` says it is a profile's, taken whole: a row or a plugin it lacks is unset, whatever a page renders for it.
    """

    values: dict[str, str]
    rows: list[Row]
    whole: bool


@dataclass(frozen=True)
class Source:
    """What every matrix form of one apply is filled from: the running matrix, and the staged edits on top.

    ``in_file`` are the rows of the config file's own matrix. ``fields`` and ``table`` are the staged edits, the
    pipeline table (None when not staged) apart from the rest. ``uploads`` are the parked files the table uses.
    """

    running: Running
    in_file: list[Row]
    fields: dict[str, str]
    table: list[Row] | None
    uploads: Uploads

    def fill(self, page: MatrixPage) -> Filled:
        """Fill ``page`` in: the running values, the staged edits, and what the page renders for anything neither has.

        A page showing a profile's matrix renders nothing of the one that is filled in, so there the rest is unset.
        """
        unset = self.running.whole or page.shows_profile
        shown = page.rows()
        unsent = {name for name in self.fields if MATRIX_PAGE_NAME[name] not in page.controls}
        rows = self._staged_rows(len(shown))
        if self.table is not None and (rows is None or self.uploads.refused):
            unsent.add(MATRIX_PIPELINES)
        rows = rows or self._running_rows([] if unset else shown)
        table = [matrixrows.row_at(rows, at) for at in range(len(shown))]
        return Filled(self._values(unset=unset), table, frozenset(unsent))

    def _staged_rows(self, count: int) -> list[Row] | None:
        """Return the staged table as it can be posted; None when there is none or ``count`` rows cannot say it."""
        if self.table is None or matrixrows.fit(self.table, self.in_file, count) is None:
            return None
        return self.uploads.rows()

    def _running_rows(self, shown: list[Row]) -> list[Row]:
        """Return the running table, with the rows the page shows past its end."""
        return [*self.running.rows, *shown[len(self.running.rows) :]]

    def _values(self, *, unset: bool) -> dict[str, str]:
        values = {**dict.fromkeys(_SWITCHES if unset else (), "0"), **self.running.values, **self.fields}
        if values.get(RINGLIMIT) == "":
            values[RINGLIMIT] = _NO_LIMIT
        return values

    def fill_rows(self, page: MatrixPage, rows: list[Row]) -> Filled | None:
        """Fill ``page`` in with ``rows`` for its table, or None when the form cannot say them."""
        fitting = matrixrows.fit(rows, self.in_file, len(page.rows()))
        return None if fitting is None else replace(self.fill(page), rows=fitting)


def read_matrix(xml: bytes) -> tuple[dict[str, str], list[Row]]:
    """Return the values the ``/matrix`` page has fields for, and the rows, of the config file's own matrix."""
    fields = presetconf.read_config(xml)
    values = {name: value for name, value in fields.items() if name in MATRIX_PAGE_NAME}
    return values, matrixrows.load(fields.get(MATRIX_PIPELINES))


def running_of(xml: bytes, page: MatrixPage, playing: str) -> Running:
    """Return the matrix that is running, by the config file ``xml`` and the ``page`` read before anything was posted.

    A form post brings the daemon back on the file's own matrix, so the one being listened to has to become it: that of
    the profile ``playing``, empty for none. The page shows it as the daemon has it in memory, where a profile saved
    over has rows the file never learned. The file's copy fills in what the page leaves out, and stands in for a page
    that shows another matrix.
    """
    values, rows = read_matrix(xml)
    stored: dict[str, StoredProfile] = json.loads(presetconf.read_config(xml)[MATRIX_PROFILES])
    copy = stored.get(playing)
    if playing and page.active == playing:
        kept = copy or {"rows": [], "post": {}}
        shown = matrixrows.with_paths(page.rows(), kept["rows"])
        rows = [*shown, *kept["rows"][len(shown) :]]
        return Running({**values, **kept["post"], **page.post_process()}, rows, whole=True)
    if copy is not None:
        return Running(*read_matrix(presetconf.apply_edits(xml, {}, profile=playing)), whole=True)
    return Running(values, rows, whole=False)


def source_of(
    xml: bytes, running: Running, edits: Mapping[str, str], verbs: Mapping[str, str], parked: Mapping[str, bytes]
) -> Source:
    """Return what an apply of ``edits`` over the config ``xml`` and its ``running`` matrix fills its forms from.

    ``verbs`` are the staged profile save and delete, checked here with the edits: ``GroundingError`` for either.
    ``parked`` are the uploads by the paths they go by, which name no file the daemon has.
    """
    # through the file's own writer, which refuses what it cannot write and gives every row all of its columns
    edited = presetconf.read_config(presetconf.apply_edits(xml, {**edits, **verbs}))
    table = matrixrows.load(edited[MATRIX_PIPELINES]) if MATRIX_PIPELINES in edits else None
    return Source(
        running=running,
        in_file=read_matrix(xml)[1],
        fields={name: value for name, value in edits.items() if name != MATRIX_PIPELINES},
        table=table,
        uploads=Uploads(table or [], parked),
    )


def whole_matrix(xml: bytes) -> tuple[Source, int]:
    """Return what the form is filled from for the matrix of the config ``xml`` to become the running one, whole.

    The matrix switch, every switch on the page and each value that stands for none are off where ``xml`` leaves them
    out, so nothing of the matrix that ran before is kept. The table ends where the ``pipelines`` of ``xml`` do, whose
    count is returned beside it: the rows past it do not play.
    """
    values, rows = read_matrix(xml)
    pipelines = presetconf.read_config(xml).get("pipelines", "")
    count = int(pipelines) if pipelines.isdecimal() else len(rows)
    off = {**dict.fromkeys(["matrix_enabled", "matrix_expand_hf", _IIR2FIR, *_SWITCHES], "0"), RINGLIMIT: ""}
    source = Source(
        running=Running({}, [], whole=True),
        in_file=[],
        fields={**off, CORRECTED_DAC: "", **values},
        table=rows[:count],
        uploads=Uploads(rows[:count], {}),
    )
    return source, count


def _unlimited(value: str | None) -> bool:
    return not value or value.startswith("-")


def same(page: MatrixPage, name: str, want: str | None, got: str | None) -> bool:
    """Whether a staged field's value read back says what was wanted, in the terms of its control on ``page``."""
    if name == MATRIX_PIPELINES:
        table = matrixrows.load(want)
        return matrixrows.same_rows(table, matrixrows.load(got), max(len(table), len(page.rows())))
    unset = _UNSET.get(name, "")
    if (want or unset) == (got or unset):
        return True
    if name == RINGLIMIT and _unlimited(want):
        return _unlimited(got)
    return name in MATRIX_PAGE_NAME and macform.same(page.controls, MATRIX_PAGE_NAME[name], want, got)
