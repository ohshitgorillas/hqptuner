"""The ``/matrix`` pages and config files a test writes out for a Mac daemon.

Both are built by plain substitution into the captures: a page's pipeline table, profile list and "Active" label, and a
file's ``<matrix>`` element. Nothing here is read back by the code under test's own parsers.
"""

import json
import re
from collections.abc import Sequence

from fake_mac_http import BEFORE_XML, MATRIX_PAGE

Row = dict[str, str]

_LISTED = re.compile(r'(<option value="">\[Default\]</option>\n).*?(</datalist>)', re.DOTALL)
_TABLE_ROW = re.compile(r"<tr>\n<td>\d+</td>.*?</tr>\n", re.DOTALL)


def row(source: int, mixdown: int, gain: str = "0", process: str = "", gainunit: str = "dB") -> Row:
    """One pipeline row as the browser stages it."""
    return {
        "source": str(source),
        "gain": gain,
        "gainunit": gainunit,
        "mixdown": str(mixdown),
        "process": process,
    }


def rows_of(*processes: str) -> list[Row]:
    """A table routing each channel to itself, one row per process chain."""
    return [row(i, i, process=process) for i, process in enumerate(processes)]


def staged(*rows: Row) -> dict[str, str]:
    """The staged field a pipeline table travels in."""
    return {"matrix_pipelines": json.dumps(list(rows))}


def _pipelines(rows: Sequence[Row]) -> str:
    return "".join(
        f'<pipeline channel="{i}" gain="{"L" * (r["gainunit"] == "Lin")}{r["gain"]}" mixdown="{r["mixdown"]}" '
        f'process="{r["process"]}" source="{r["source"]}"/>'
        for i, r in enumerate(rows)
    )


def with_matrix(*rows: Row, xml: bytes = BEFORE_XML, plugins: str = "", **attrs: str) -> bytes:
    """``xml`` with a ``<matrix>`` element holding ``rows`` and the ``plugins`` markup, as a file the daemon wrote."""
    shown = {"enabled": "0", "engine": "1", "expand_hf": "0", "iir2fir": "0", "ringlimit": "-1", **attrs}
    opened = "<matrix " + " ".join(f'{name}="{value}"' for name, value in shown.items()) + ">"
    chain = f"<post_process>{plugins}</post_process>" if plugins else ""
    return xml.replace(b"</engine>", f"{opened}{_pipelines(rows)}{chain}</matrix></engine>".encode())


def with_profile(name: str, *rows: Row, xml: bytes = BEFORE_XML, plugins: str = "") -> bytes:
    """``xml`` with one more ``<matrix_profile>`` of that name."""
    chain = f"<post_process>{plugins}</post_process>" if plugins else ""
    return xml.replace(
        b"</engine>", f'<matrix_profile name="{name}">{_pipelines(rows)}{chain}</matrix_profile></engine>'.encode()
    )


def _page_row(index: int, shown: Row) -> str:
    return (
        f"<tr>\n<td>{index + 1}</td>\n"
        f'<td><select name="source_{index}"><option value="0">1</option>'
        f'<option value="{shown["source"]}" selected>x</option></select></td>\n'
        f'<td><input type="number" name="gain_{index}" value="{shown["gain"]}" step="0.01"/></td>\n'
        f'<td><select name="gainunit_{index}"><option value="{shown["gainunit"]}"" selected>x</option></select></td>\n'
        f'<td><select name="mixdown_{index}"><option value="0">1</option>'
        f'<option value="{shown["mixdown"]}" selected>x</option></select></td>\n'
        f'<td><input type="text" size="128" name="process_{index}" value="{shown["process"]}"></td>\n'
        f'<td><input type="checkbox" name="plot_{index}" value="1"/></td>\n'
        f'<td><input type="file" accept="wav,txt" name="filter_{index}" multiple/></td>\n</tr>\n'
    )


def matrix_page(*rows: Row, page: str = MATRIX_PAGE, active: str = "[Default]") -> str:
    """The captured page with ``rows`` in its pipeline table, where given, and ``active`` as its playing profile."""
    if rows:
        head, _, _ = page.partition("<tr>\n<td>1</td>")
        tail = page[[m.end() for m in _TABLE_ROW.finditer(page)][-1] :]
        page = head + "".join(_page_row(i, shown) for i, shown in enumerate(rows)) + tail
    return page.replace("<b>Active: </b>[Default]", f"<b>Active: </b>{active}")


def listing(*names: str, page: str = MATRIX_PAGE) -> str:
    """``page`` with these profiles in its list, the unnamed default apart."""
    options = "".join(f'<option value="{name}">{name}</option>\n' for name in names)
    return _LISTED.sub(lambda m: m.group(1) + options + m.group(2), page)


def ticked(name: str, page: str = MATRIX_PAGE) -> str:
    """``page`` with the box ``name`` rendered checked."""
    return page.replace(f'name="{name}" value="1"/>', f'name="{name}" value="1" checked/>')
