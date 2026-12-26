"""The pipeline table as the Mac ``/matrix`` form takes it: as many rows as the page has, each compared by what it does.

The page renders as many rows as the ``pipelines`` setting, while the browser stages every row the config file holds and
can add more.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from hqptuner.conf.mac.macform import same_number

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

#: One pipeline row, by the columns of the table.
Row = dict[str, str]

COLUMNS = ("source", "gain", "gainunit", "mixdown", "process")
_AS_TEXT = ("source", "gainunit", "mixdown")


def dump(rows: Iterable[Row]) -> str:
    """Return a table as the JSON it is staged and read back in (``matrixconf.read_pipelines``)."""
    return json.dumps(list(rows), sort_keys=True, separators=(",", ":"))


def load(value: str | None) -> list[Row]:
    """Return the table ``value`` holds as that JSON; none for a config with no matrix."""
    rows: list[Row] = json.loads(value or "[]")
    return rows


def stages(process: str) -> list[str]:
    """Return the stages of a process chain, in order."""
    return [stage for stage in process.split(",") if stage]


def names_any(rows: Iterable[Row], paths: Iterable[str]) -> bool:
    """Whether a stage of any row's process chain is one of ``paths``."""
    wanted = set(paths)
    return any(stage in wanted for row in rows for stage in stages(row["process"]))


def _unset(at: int) -> Row:
    """Return the daemon's own unset row for channel ``at``: that channel to itself, unchanged."""
    return {"source": str(at), "gain": "0", "gainunit": "dB", "mixdown": str(at), "process": ""}


def row_at(rows: Sequence[Row], at: int) -> Row:
    """Return row ``at`` of a table, the unset row where the table ends before it."""
    return rows[at] if at < len(rows) else _unset(at)


def _same_stage(one: str, other: str) -> bool:
    """Whether two stages are the same: a filter's path is the same as its bare name, by which the page shows it."""
    bare, path = sorted((one, other), key=lambda stage: "/" in stage)
    return one == other or ("/" not in bare and path.endswith(f"/{bare}"))


def stages_beside(row: Row, others: Iterable[Row]) -> list[str]:
    """Return the stages of ``row`` that none of ``others`` has, in order."""
    known = [stage for other in others for stage in stages(other["process"])]
    return [stage for stage in stages(row["process"]) if not any(_same_stage(stage, held) for held in known)]


def _same_row(one: Row, other: Row) -> bool:
    chains = stages(one["process"]), stages(other["process"])
    return (
        all(one[column] == other[column] for column in _AS_TEXT)
        and same_number(one["gain"], other["gain"])
        and len(chains[0]) == len(chains[1])
        and all(map(_same_stage, *chains))
    )


def with_paths(shown: Sequence[Row], stored: Sequence[Row]) -> list[Row]:
    """Return the rows a page shows, each filter by the path the same row of ``stored`` has it at, where it has one."""
    return [{**row, "process": _with_paths(row, stored[at : at + 1])} for at, row in enumerate(shown)]


def _with_paths(row: Row, stored: Sequence[Row]) -> str:
    known = [stage for other in stored for stage in stages(other["process"])]
    return ",".join(
        next((path for path in known if _same_stage(stage, path)), stage) for stage in stages(row["process"])
    )


def same_rows(want: Sequence[Row], got: Sequence[Row], count: int) -> bool:
    """Whether the first ``count`` rows of two tables do the same."""
    return all(_same_row(row_at(want, at), row_at(got, at)) for at in range(count))


def fit(staged: Sequence[Row], in_file: Sequence[Row], count: int) -> list[Row] | None:
    """Return the ``count`` rows a page posts for a ``staged`` table, or None when the page cannot say it.

    A page row past the staged ones is posted unset, so a row taken out stops playing. A staged row past the page is
    left alone when the config file already has it, and otherwise has nowhere to go: a table is never cut short.
    """
    if any(not _same_row(staged[at], row_at(in_file, at)) for at in range(count, len(staged))):
        return None
    return [row_at(staged, at) for at in range(count)]
