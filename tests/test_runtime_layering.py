"""The layer order holds at runtime, not just at import time.

``api > core > presets > lanes > engine > conf`` is gated by
``lint-imports``, which sees imports only. A lower layer can still reach upward
without importing anything: handed the manager, it reads ``manager.<attr>`` and
gets an object built in a layer above it. That read is the inversion the import
contract cannot see, and these cases look for it.

Which manager attributes count is not written down here. A manager is built the
way the suite builds one, and every attribute it holds is classed by the layer
its value's type is defined in (``hqptuner.<layer>.…``). A module under a lower
layer then may not read any attribute so classed, whether as ``x.<attr>`` or as
``getattr(x, "<attr>")``. What the module needs from above is handed in by its
caller as an argument instead.
"""

import ast
import re
from bisect import bisect_left
from collections.abc import AsyncIterator, Iterator
from itertools import chain
from pathlib import Path

import pytest
from virtual_clock import VirtualClock

import hqptuner
from hqptuner.config import Config
from hqptuner.core.manager import ConnectionManager

#: The package root every layer directory sits under.
PACKAGE_ROOT = Path(hqptuner.__file__).resolve().parent

#: Every layer directory, top to bottom.
LAYERS = ("api", "core", "presets", "lanes", "engine", "conf")

#: Layers allowed to read a preset-store object off the manager: presets and above.
AT_OR_ABOVE_PRESETS = LAYERS[: LAYERS.index("presets") + 1]

#: Layers allowed to read connection state off the manager: every layer but the bottom one.
ABOVE_CONF = LAYERS[: LAYERS.index("conf")]


@pytest.fixture
async def manager(tmp_path: Path) -> AsyncIterator[ConnectionManager]:
    """A manager as the suite builds one, never started: only its attributes are read."""
    built = ConnectionManager(
        Config(
            hqp_host="127.0.0.1",
            backup_dir=tmp_path / "backups",
            preset_dir=tmp_path / "presets",
        ),
        clock=VirtualClock(),
    )
    yield built
    await built.aclose()


def attributes_from_layer(manager: ConnectionManager, layer: str) -> frozenset[str]:
    """Names of the manager's attributes whose value's type is defined under ``hqptuner.<layer>``."""
    prefix = f"hqptuner.{layer}"
    return frozenset(
        name
        for name, value in vars(manager).items()
        if type(value).__module__ == prefix or type(value).__module__.startswith(prefix + ".")
    )


def _attribute_read(node: ast.AST) -> str | None:
    """The attribute name ``node`` reads, as ``x.name`` or ``getattr(x, "name", ...)``."""
    if isinstance(node, ast.Attribute):
        return node.attr
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "getattr"
        and len(node.args) >= 2
        and isinstance(node.args[1], ast.Constant)
        and isinstance(node.args[1].value, str)
    ):
        return node.args[1].value
    return None


def _reads_near(node: ast.AST, names: frozenset[str], lines: list[int]) -> Iterator[ast.AST]:
    """The reads of ``names`` at or under ``node``, looking only into nodes that span one of the sorted ``lines``.

    A node whose span holds no such line cannot hold a read of a name that the
    text spells only on those lines; a node with no position is looked into.
    """
    if _attribute_read(node) in names:
        yield node
    for child in ast.iter_child_nodes(node):
        start = getattr(child, "lineno", None)
        if start is not None:
            at = bisect_left(lines, start)
            if at == len(lines) or lines[at] > getattr(child, "end_lineno", start):
                continue
        yield from _reads_near(child, names, lines)


def reads_in(path: Path, names: frozenset[str], spelled: re.Pattern[str]) -> list[str]:
    """Every read of one of ``names`` in the module at ``path``, as ``path:line attr``.

    A read of a name sits on a line that spells it, so only the nodes spanning
    such a line are looked into, and a module that never spells one is not parsed.
    """
    source = path.read_text(encoding="utf-8")
    lines = [number for number, line in enumerate(source.splitlines(), 1) if spelled.search(line)]
    if not lines:
        return []
    shown = path.relative_to(PACKAGE_ROOT)
    reads = _reads_near(ast.parse(source, filename=str(path)), names, lines)
    return [f"{shown}:{getattr(node, 'lineno', 0)} {_attribute_read(node)}" for node in reads]


def reads_by_layer(names: frozenset[str]) -> dict[str, list[str]]:
    """Every read of one of ``names`` in each layer, as ``path:line attr``, sorted, one scan of the package."""
    spelled = re.compile("|".join(map(re.escape, names)))
    return {
        layer: sorted(
            chain.from_iterable(reads_in(path, names, spelled) for path in (PACKAGE_ROOT / layer).rglob("*.py"))
        )
        for layer in LAYERS
    }


def reads_under(found: dict[str, list[str]], layers: tuple[str, ...]) -> list[str]:
    """The reads ``found`` holds for the modules under ``layers``, sorted."""
    return sorted(chain.from_iterable(found[layer] for layer in layers))


def test_every_read_of_a_preset_store_object_off_the_manager_sits_at_or_above_presets(
    manager: ConnectionManager,
) -> None:
    found = reads_by_layer(attributes_from_layer(manager, "presets"))
    assert reads_under(found, LAYERS) == reads_under(found, AT_OR_ABOVE_PRESETS)


def test_every_read_of_connection_state_off_the_manager_sits_above_conf(
    manager: ConnectionManager,
) -> None:
    found = reads_by_layer(attributes_from_layer(manager, "core"))
    assert reads_under(found, LAYERS) == reads_under(found, ABOVE_CONF)
