"""The Mac daemon's ``/config`` form: its controls, and the values a config XML gives them.

A Mac daemon takes persistent settings as one whole ``POST /config`` (docs/protocol.md §3.6), so every field of the
page has to be sent, filled from the daemon's own ``hqplayerd.xml``. ``presetconf.read_config`` answers for the fields
every daemon's page has; the fields only the Mac page has are read here and kept out of ``presetconf``'s maps, which
feed presets and ``GET /api/config`` on every platform.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, Tag

from hqptuner.conf import presetconf
from hqptuner.conf.fixedvol import FIXED_ENABLED, FIXED_LEVEL
from hqptuner.conf.formparse import attr
from hqptuner.conf.matrixconf import MATRIX_PIPELINES
from hqptuner.conf.matrixprofiles import MATRIX_PROFILES
from hqptuner.conf.xmledit import find_element, get_attr

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

COREAUDIO_DEVICE = "coreaudio_device"
#: Backend -> the fields naming the device it plays to.
_BACKEND_DEVICES = {
    "coreaudio": (COREAUDIO_DEVICE,),
    "network": (presetconf.NET_DEVICE,),
    "combo": (COREAUDIO_DEVICE, presetconf.NET_DEVICE),
}
#: The fields of the local backends of other platforms. No Mac page has them, and nothing plays through them there.
_OTHER_BACKENDS = ("alsa_", "asio_", "wasapi_")
#: What an unset device reads as: ``net_device`` joins an empty address and an empty device with its slash.
_NO_DEVICE = frozenset({"", "/"})

#: Page field -> (element tag, attribute), for the fields only the Mac page has (readme §1.2, §1.3.4).
_FORM_ONLY: dict[str, tuple[str, str]] = {
    "multicore": ("engine", "multicore"),
    "ecores": ("engine", "ecores"),
    "lpcores": ("engine", "lpcores"),
    "nblocks": ("engine", "nblocks"),
    "sdm_nocleanup": ("engine", "sdm_nocleanup"),
    COREAUDIO_DEVICE: ("coreaudio", "device"),
    "coreaudio_offset": ("coreaudio", "channel_offset"),
    "coreaudio_bits": ("coreaudio", "dac_bits"),
    "coreaudio_dop": ("coreaudio", "pack_sdm"),
    "coreaudio_anydsd": ("coreaudio", "any_dsd"),
}
CHECKBOX = "checkbox"
SELECT = "select"
_NUMBER = "number"
_DECIMAL = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)")
VOLUME_FIXED = "volume_fixed"
#: ``volume_fixed`` at -6 dB. The page's one box says on or off, so this level is written by no form.
VOLUME_FIXED_LOW = "2"
#: The fields that fix the output level. One the form cannot carry is posted as the running file has it.
FIXED_LEVELS = frozenset({VOLUME_FIXED, FIXED_ENABLED, FIXED_LEVEL})
#: Values a config XML holds for a box that is off; an absent attribute is off too.
_OFF = frozenset({"", "0"})


@dataclass(frozen=True)
class PageControl:
    """One control of the settings form, as the page renders it.

    ``sends`` is a checkbox's ``value`` attribute, and any other control's rendered value. A select with nothing marked
    selected renders an empty one, never its first option: a browser sends that option, which switches the output device
    whenever the configured one is not listed. ``checked`` is a box ticked, or a select with an option marked, and
    ``offers`` are the values of a select's options.
    """

    kind: str
    sends: str
    checked: bool
    offers: frozenset[str] = frozenset()


def page_controls(html: str) -> dict[str, PageControl]:
    """Return the settings form's controls by field name; the profile form lower on the page is not part of it."""
    return dict(_cached_controls(html))


# An apply reads the same page again on every pass, and building the tree is nearly all of a read's cost, so a page is
# read once and each caller gets a dict of its own. The controls in it are immutable. The bound covers both of the
# daemon's forms before and after a few changes.
@lru_cache(maxsize=8)
def _cached_controls(html: str) -> dict[str, PageControl]:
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
        sends = (attr(chosen, "value") or "") if isinstance(chosen, Tag) else ""
        offers = frozenset(attr(option, "value") or "" for option in el.find_all("option"))
        return PageControl(SELECT, sends, checked=isinstance(chosen, Tag), offers=offers)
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


def played_devices(fields: Mapping[str, str]) -> tuple[str, ...]:
    """Return the page fields that name the device of each backend ``fields`` plays through."""
    return _BACKEND_DEVICES.get(fields.get("backend", ""), ())


def output_devices(fields: Mapping[str, str]) -> dict[str, str]:
    """Return the configured device of each backend ``fields`` plays through; the other backend's is left out."""
    return {name: fields[name] for name in played_devices(fields) if fields.get(name, "") not in _NO_DEVICE}


def whole_config(xml: bytes, boxes: Collection[str]) -> dict[str, str]:
    """Return what the ``/config`` form is to say for ``xml`` to become the running config, whatever ran before.

    ``boxes`` are the page's checkboxes: one ``xml`` leaves out is off, and one no field is known for keeps what the
    page renders. The ``/matrix`` page's fields are not part of it, nor is the list of saved matrix profiles.
    """
    known = presetconf.FIELD_MAP.keys() | _FORM_ONLY.keys()
    elsewhere = presetconf.MATRIX_PAGE_NAME.keys() | {MATRIX_PIPELINES, MATRIX_PROFILES}
    said = {
        name: value
        for name, value in read_fields(xml).items()
        if name not in elsewhere and not name.startswith(_OTHER_BACKENDS)
    }
    return {**dict.fromkeys(known.intersection(boxes), "0"), **said}


def idle_fields(fields: Mapping[str, str]) -> frozenset[str]:
    """Return the fields nothing audible depends on while the rest of ``fields`` is as it is.

    Those are the device of a backend it does not play through, which the daemon drops where its page does not list it,
    and the level of a fixed volume that is off, which the config file holds in a comment.
    """
    idle = {COREAUDIO_DEVICE, presetconf.NET_DEVICE} - output_devices(fields).keys()
    return frozenset(idle if _is_on(fields.get(FIXED_ENABLED)) else {*idle, FIXED_LEVEL})


def not_carried(page: Mapping[str, PageControl], edits: Mapping[str, str]) -> frozenset[str]:
    """Return the staged edits the form on ``page`` cannot say.

    Those are a field it has no control for, and ``volume_fixed`` at -6 dB, which its one box would set to
    another level. Where the same edits switch the fixed volume off, that level was to take its place, so switching it
    off alone would leave no fixed level at all: it is not carried either, nor a level staged for it.
    """
    absent = edits.keys() - page.keys()
    if edits.get(VOLUME_FIXED) == VOLUME_FIXED_LOW:
        absent |= {VOLUME_FIXED}
        if not _is_on(edits.get(FIXED_ENABLED, "1")):
            absent |= edits.keys() & {FIXED_ENABLED, FIXED_LEVEL}
    return frozenset(absent)


def said_once(running: Mapping[str, str], intended: Mapping[str, str]) -> frozenset[str]:
    """Return ``volume_fixed`` where its box cannot say which level is meant, so posting it again says nothing new.

    That is so when either the file or the apply has it at -6 dB and the apply wants it on.
    """
    levels = (running.get(VOLUME_FIXED), intended.get(VOLUME_FIXED))
    return frozenset({VOLUME_FIXED} if VOLUME_FIXED_LOW in levels and _is_on(levels[1]) else ())


def _is_on(value: str | None) -> bool:
    return value is not None and value not in _OFF


def same_number(want: str | None, got: str | None) -> bool:
    """Whether two values are the same decimal number, however it is spelled."""
    if want is None or got is None:
        return False
    return bool(_DECIMAL.fullmatch(want) and _DECIMAL.fullmatch(got)) and float(want) == float(got)


def same(page: Mapping[str, PageControl], field: str, want: str | None, got: str | None) -> bool:
    """Whether a value read back says what was wanted, in the terms of the field's control on ``page``.

    The daemon writes the file, so equal settings can be spelled differently: a box is on or off, whatever the on value
    is, and a number is its value. ``volume_fixed`` is on at one of two levels, ``2`` and everything else that is on.
    """
    control = page.get(field)
    if want == got:
        return True
    if control is None:
        return False
    if control.kind == CHECKBOX:
        same_level = field != VOLUME_FIXED or VOLUME_FIXED_LOW not in (want, got)
        return _is_on(want) == _is_on(got) and same_level
    return control.kind == _NUMBER and same_number(want, got)


def body(page: Mapping[str, PageControl], values: Mapping[str, str]) -> dict[str, str]:
    """Return the whole form as a browser submits it, each control set to its entry in ``values``.

    A control ``values`` has no entry for keeps what the page renders. A box that is on sends its ``value`` attribute
    and a box that is off is left out: a raw ``0`` or ``on`` makes the daemon refuse the form.
    """
    sent: dict[str, str] = {}
    for name, control in page.items():
        value = values.get(name)
        if control.kind != CHECKBOX:
            sent[name] = control.sends if value is None else value
        elif control.checked if value is None else _is_on(value):
            sent[name] = control.sends
    return sent
