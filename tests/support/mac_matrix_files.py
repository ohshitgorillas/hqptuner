"""The ``/matrix`` pages and config files a test writes out for a Mac daemon, and the staged fields aimed at them.

Both are built by plain substitution into the captures: a page's pipeline table, profile list and "Active" label, and a
file's ``<matrix>`` element. Nothing here is read back by the code under test's own parsers.
"""

import json
import re
from collections.abc import Mapping, Sequence

from fake_mac_http import BEFORE_XML, MATRIX_PAGE, Left
from mac_pages import options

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


def save(name: str, *rows: Row, presets: Sequence[str] | None = None) -> dict[str, str]:
    """The staged save of ``rows``, ``UNFILED_ROWS`` where none are given, aimed at the stored ``presets`` as well."""
    edit: dict[str, object] = {"name": name, "rows": list(rows or UNFILED_ROWS)}
    if presets is not None:
        edit["presets"] = list(presets)
    return {"matrix_profile_save": json.dumps(edit)}


def delete(name: str) -> dict[str, str]:
    """The staged deletion of a profile, aimed at no stored preset."""
    return {"matrix_profile_delete": json.dumps({"name": name, "presets": []})}


def posted_row(fields: Mapping[str, str], index: int) -> Row:
    """Pipeline row ``index`` as a post's fields carried it."""
    return {column: fields[f"{column}_{index}"] for column in row(0, 0)}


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
    return _LISTED.sub(lambda m: m.group(1) + options(*names) + m.group(2), page)


def ticked(name: str, page: str = MATRIX_PAGE) -> str:
    """``page`` with the box ``name`` rendered checked."""
    return page.replace(f'name="{name}" value="1"/>', f'name="{name}" value="1" checked/>')


#: The stock profile of the captures beside "Default".
STOCK = "Mch-to-Stereo mixdown"
#: The profile list as captured, with no profile, with the stock one gone, and with "Night" added.
BOTH = listing("Default", STOCK)
EMPTY = listing()
WITHOUT_STOCK = listing("Default")
WITH_NIGHT = listing("Default", STOCK, "Night")
#: A save the daemon took: its page lists "Night".
NIGHT_SAVED = Left(page=WITH_NIGHT)

#: Rows as a user has them on screen, at gains no file or page here holds.
UNFILED_ROWS = [row(0, 1, "-1.5"), row(1, 0, "-1.6")]
LOWPASS = "iir:type=lp;f=90;q=0.7"
#: The directory the daemon stores uploads in, and the names it gives the uploads of the first row and of the second.
HOME = "/var/lib/hqplayer/home"
FIRST = f"{HOME}/impulse_0-0.wav"
SECOND = f"{HOME}/impulse_1-0.wav"

#: The staged switch that turns the crossfeed on, its plugin as a file holds it, and a file holding it.
CROSSFEED = {"post_bauer_enabled": "1"}
CROSSFEED_PLUGIN = '<plugin enabled="1" type="bauer"/>'
CROSSFED = with_matrix(*rows_of("", ""), plugins=CROSSFEED_PLUGIN)
#: The same plugin with a level of its own.
CROSSFEED_AT_6 = '<plugin enabled="1" level="6" type="bauer"/>'
#: A post-process chain correcting for a DAC the captured page does not list.
CORRECTION_PLUGIN = '<plugin dac0="Holo" enabled="1" type="correction"/>'
