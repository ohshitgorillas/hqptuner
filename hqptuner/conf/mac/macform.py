"""The Mac daemon's ``/config`` form: its controls, and the values a config XML gives them.

A Mac daemon takes persistent settings as one whole ``POST /config`` (docs/protocol.md §3.6), so every field of the
page has to be sent, filled from the daemon's own ``hqplayerd.xml``. ``presetconf.read_config`` answers for the fields
every daemon's page has; the fields only the Mac page has are read here and kept out of ``presetconf``'s maps, which
feed presets and ``GET /api/config`` on every platform.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, Tag

from hqptuner.conf import presetconf
from hqptuner.conf.formparse import attr
from hqptuner.conf.xmledit import find_element, get_attr

if TYPE_CHECKING:
    from collections.abc import Mapping

#: Page field -> (element tag, attribute), for the fields only the Mac page has (readme §1.2, §1.3.4).
_FORM_ONLY: dict[str, tuple[str, str]] = {
    "multicore": ("engine", "multicore"),
    "ecores": ("engine", "ecores"),
    "lpcores": ("engine", "lpcores"),
    "nblocks": ("engine", "nblocks"),
    "sdm_nocleanup": ("engine", "sdm_nocleanup"),
    "coreaudio_device": ("coreaudio", "device"),
    "coreaudio_offset": ("coreaudio", "channel_offset"),
    "coreaudio_bits": ("coreaudio", "dac_bits"),
    "coreaudio_dop": ("coreaudio", "pack_sdm"),
    "coreaudio_anydsd": ("coreaudio", "any_dsd"),
}
_CHECKBOX = "checkbox"
#: Values a config XML holds for a box that is off; an absent attribute is off too.
_OFF = frozenset({"", "0"})


@dataclass(frozen=True)
class PageControl:
    """One control of the settings form, as the page renders it.

    ``sends`` is a checkbox's ``value`` attribute, and any other control's rendered value. A select with nothing marked
    selected renders an empty one, never its first option: a browser sends that option, which switches the output device
    whenever the configured one is not listed.
    """

    kind: str
    sends: str
    checked: bool


def page_controls(html: str) -> dict[str, PageControl]:
    """Return the settings form's controls by field name; the profile form lower on the page is not part of it."""
    form = BeautifulSoup(html, "html.parser").find("form", method="post")
    controls: dict[str, PageControl] = {}
    for el in form.find_all(["input", "select"]) if isinstance(form, Tag) else []:
        name = attr(el, "name")
        if name:  # the submit button is nameless
            controls[name] = _control(el)
    return controls


def _control(el: Tag) -> PageControl:
    if el.name == "select":
        chosen = el.find("option", selected=True)
        return PageControl("select", (attr(chosen, "value") or "") if isinstance(chosen, Tag) else "", checked=False)
    return PageControl(attr(el, "type") or "text", attr(el, "value") or "", checked=el.has_attr("checked"))


def read_fields(xml: bytes) -> dict[str, str]:
    """Return every page field ``xml`` has a value for, beside the other fields ``presetconf.read_config`` reads."""
    fields = presetconf.read_config(xml)
    for name, (tag, attribute) in _FORM_ONLY.items():
        element = find_element(xml, tag)
        value = get_attr(element.group(0), attribute) if element is not None else None
        if value is not None:
            fields[name] = value
    return fields


def edited_fields(xml: bytes, edits: Mapping[str, str]) -> dict[str, str]:
    """Return ``read_fields`` of ``xml`` with ``edits`` applied, each meaning what it means to a restore."""
    form_only = {field: value for field, value in edits.items() if field in _FORM_ONLY}
    shared = {field: value for field, value in edits.items() if field not in _FORM_ONLY}
    return {**read_fields(presetconf.apply_edits(xml, shared)), **form_only}


def body(page: Mapping[str, PageControl], values: Mapping[str, str]) -> dict[str, str]:
    """Return the whole form as a browser submits it, each control set to its entry in ``values``.

    A control ``values`` has no entry for keeps what the page renders. A box that is on sends its ``value`` attribute
    and a box that is off is left out: a raw ``0`` or ``on`` makes the daemon refuse the form.
    """
    sent: dict[str, str] = {}
    for name, control in page.items():
        value = values.get(name)
        if control.kind != _CHECKBOX:
            sent[name] = control.sends if value is None else value
        elif control.checked if value is None else value not in _OFF:
            sent[name] = control.sends
    return sent
