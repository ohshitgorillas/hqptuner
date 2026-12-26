"""The parked filters a staged pipeline table names, on their way to the Mac daemon.

The browser puts an upload in a row by the path it is parked for, which names no file the daemon has. The ``/matrix``
form takes the file itself in the row's file input, stores it under a name of its own and writes that path into the row
(docs/matrix-spec.md, "Filter upload"), so the row is posted without the placeholder and given the assigned name after.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hqptuner.conf.mac import matrixrows

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from hqptuner.conf.mac.matrixrows import Row

_NO_ROW: Row = {"process": ""}


def used_by(value: str, paths: Mapping[str, bytes]) -> set[str]:
    """Return the ``paths`` a staged pipeline table names."""
    chains = (matrixrows.stages(row.get("process", "")) for row in matrixrows.load(value))
    return {stage for chain in chains for stage in chain if stage in paths}


class Uploads:
    """One table's uploads: what each row is still waiting for, and the names the daemon gave the ones it took."""

    def __init__(self, table: Sequence[Row], parked: Mapping[str, bytes]) -> None:
        """Take the table as staged, and the parked files by the paths it names them with."""
        self._table = table
        self._parked = parked
        self._names: dict[int, list[str]] = {}
        #: The rows the daemon gave names that cannot be this upload's.
        self.refused: set[int] = set()

    def _wanted(self, at: int) -> list[str]:
        """Return the parked paths row ``at`` names, in stage order."""
        return [stage for stage in matrixrows.stages(self._table[at]["process"]) if stage in self._parked]

    @property
    def waiting(self) -> list[int]:
        """The rows with a file the daemon has yet to take."""
        return [at for at in range(len(self._table)) if self._wanted(at) and at not in {*self._names, *self.refused}]

    def rows(self) -> list[Row]:
        """Return the table as it can be posted: each upload by its assigned name, and left out while it has none."""
        return [self._posted(at) for at in range(len(self._table))]

    def _posted(self, at: int) -> Row:
        row = self._table[at]
        if not self._wanted(at):
            return row
        names = iter(self._names.get(at, ()))
        stages = matrixrows.stages(row["process"])
        chain = (next(names, "") if stage in self._parked else stage for stage in stages)
        return {**row, "process": ",".join(stage for stage in chain if stage)}

    def named(self, rows: Sequence[Row]) -> list[Row] | None:
        """Return ``rows`` with each parked path by the name the daemon gave that file; None when one has no name.

        A file used in several rows got a name in each, so a row takes its own before another's.
        """
        given = {at: dict(zip(self._wanted(at), names, strict=True)) for at, names in self._names.items()}
        anywhere = {path: name for names in given.values() for path, name in names.items()}
        named: list[Row] = []
        for at, row in enumerate(rows):
            names = {**anywhere, **given.get(at, {})}
            chain = matrixrows.stages(row["process"])
            if any(stage in self._parked and stage not in names for stage in chain):
                return None
            named.append({**row, "process": ",".join(names.get(stage, stage) for stage in chain)})
        return named

    def files(self) -> dict[str, list[tuple[str, bytes]]]:
        """Return the files to send, by file input: the name and bytes of each, in stage order."""
        return {
            f"filter_{at}": [(path.rpartition("/")[2], self._parked[path]) for path in self._wanted(at)]
            for at in self.waiting
        }

    def _added(self, at: int, in_file: Sequence[Row]) -> list[str]:
        """Return the stages the config file has in row ``at`` that its posted row has not, in order."""
        found = in_file[at] if at < len(in_file) else _NO_ROW
        return matrixrows.stages_beside(found, [self._posted(at)])

    def blocked(self, in_file: Sequence[Row]) -> bool:
        """Whether a waiting row still has a stage it is to lose.

        The daemon gives a replacement the name it gave the file it replaces, so with the old stage in place nothing
        would tell a file that was taken from one that was refused.
        """
        return any(self._added(at, in_file) for at in self.waiting)

    def take(self, in_file: Sequence[Row]) -> None:
        """Note the names the daemon gave the files of each waiting row, read from its config file after the post."""
        for at in self.waiting:
            names = self._added(at, in_file)
            if len(names) == len(self._wanted(at)) and not self._clashes(at, names):
                self._names[at] = names

    def _clashes(self, at: int, names: list[str]) -> bool:
        """Whether another row uses one of ``names``, whose file the upload then overwrote."""
        others = [row for other, row in enumerate(self.rows()) if other != at]
        return len(matrixrows.stages_beside({"process": ",".join(names)}, others)) < len(names)

    def refuse(self, in_file: Sequence[Row]) -> None:
        """Give up on each waiting row the daemon gave names that cannot be its files'."""
        self.refused |= {at for at in self.waiting if self._added(at, in_file)}
