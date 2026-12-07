#!/usr/bin/env python3
"""Gate: the browser e2e stack redirects every filesystem path the app writes.

The e2e app is a real subprocess reading its whole configuration from
``HQPTUNER_*`` environment variables, and the harness sets those in one place
(``tests/e2e/support/stack.py``, ``_app_env``). Any path it does not redirect
falls back to the default in ``hqptuner/config.py``, which points inside the
repo, so the app boots on the developer's own saved state and writes back into
the checkout.

That is not cosmetic. The narrowing facets filter the filter enumerations, so a
single saved facet empties a chain selector and the browser reads it as the
engine offering nothing: the suite goes red on a machine whose only sin was
using the app.

So the rule is mechanical, over every ``Path``-typed field on ``Config``:

- A field that reads an ``HQPTUNER_*`` variable has that variable set in
  ``_app_env``, or carries a line of prose in ``EXEMPT`` saying why it is not.
  The variable is the one the field's own reader names, not one guessed from
  the field's name.
- A field that reads no variable passes only if ``config.py`` declares it as a
  ``Store``: a store resolves inside the state folder, so redirecting the folder
  redirects it. Any other such field has nothing that could move it.
- An exemption naming no field fails too: a stale reason is the same drift one
  layer up.

Both files are read as source, never imported: a gate that imports the app is a
gate that can go red for reasons of its own.

Usage: ``python scripts/gates/testing/check_e2e_isolation.py``
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent

CONFIG = ROOT / "hqptuner" / "config.py"
STACK = ROOT / "tests" / "e2e" / "support" / "stack.py"

#: The readers a ``Path`` field's default calls, each taking the variable's suffix as its first argument.
READERS = ("_env", "_optional_path")

#: Path fields the stack deliberately leaves at their default, name to reason.
#: Read-only inputs only: a field the app WRITES can never be exempt, because the
#: write lands in the checkout.
EXEMPT: dict[str, str] = {
    "data_dir": "shipped read-only metadata, never written; the tests want the real tables",
}


def _variable(node: ast.expr) -> str:
    """Return the ``HQPTUNER_*`` variable the first reader call under ``node`` reads, or ``""`` for none."""
    for child in ast.walk(node):
        if not isinstance(child, ast.Call) or not isinstance(child.func, ast.Name):
            continue
        if child.func.id not in READERS or not child.args:
            continue
        first = child.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            return f"HQPTUNER_{first.value}"
    return ""


def path_fields(config_source: str) -> dict[str, str]:
    """Field name to the variable it reads (``""`` for none), for every ``Path``-typed field on ``Config``."""
    tree = ast.parse(config_source)
    body = next(node.body for node in ast.walk(tree) if isinstance(node, ast.ClassDef) and node.name == "Config")
    return {
        node.target.id: _variable(node.value) if node.value is not None else ""
        for node in body
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and isinstance(node.annotation, ast.Name)
        and node.annotation.id == "Path"
    }


def stores(config_source: str) -> set[str]:
    """Return the ``Config`` attribute each ``Store(...)`` in the config names as its first argument."""
    return {
        node.args[0].value
        for node in ast.walk(ast.parse(config_source))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Store"
        and node.args
        and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    }


def redirected(stack_source: str) -> set[str]:
    """Every string key of a dict literal inside the stack's ``_app_env``."""
    function = next(
        node
        for node in ast.walk(ast.parse(stack_source))
        if isinstance(node, ast.FunctionDef) and node.name == "_app_env"
    )
    return {
        key.value
        for node in ast.walk(function)
        if isinstance(node, ast.Dict)
        for key in node.keys
        if isinstance(key, ast.Constant) and isinstance(key.value, str)
    }


def failures(config_source: str, stack_source: str, exempt: dict[str, str] | None = None) -> list[str]:
    """One line per path the e2e app would write into the checkout, and per stale exemption."""
    if exempt is None:
        exempt = EXEMPT
    fields = path_fields(config_source)
    store_fields = stores(config_source)
    env = redirected(stack_source)
    lines: list[str] = []
    for name, variable in sorted(fields.items()):
        if name in exempt:
            continue
        if variable and variable not in env:
            lines.append(f"_app_env does not set {variable}, which Config.{name} reads; the e2e app writes to the repo")
        elif not variable and name not in store_fields:
            lines.append(f"Config.{name} reads no HQPTUNER_* variable and is no Store; the e2e stack cannot move it")
    stale = sorted(set(exempt) - set(fields))
    lines.extend(f"EXEMPT names {name!r}, which is not a Path field on Config" for name in stale)
    return lines


def main() -> int:
    """Report every path the e2e app would write into the repo, and every exemption that names nothing."""
    lines = failures(CONFIG.read_text(encoding="utf-8"), STACK.read_text(encoding="utf-8"))
    for line in lines:
        print(line)
    return 1 if lines else 0


if __name__ == "__main__":
    raise SystemExit(main())
