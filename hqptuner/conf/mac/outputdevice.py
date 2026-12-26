"""The output device a Mac daemon's config file names, as one identity.

CoreAudio gives a device a numeric id and a name, and the ``<coreaudio>`` element holds both (readme §1.3.4). The
``/config`` form writes the id alone, so whatever reads or rewrites the file takes the two together: one device's id
beside another's name says nothing true.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.mac.macform import COREAUDIO_DEVICE
from hqptuner.conf.xmledit import find_element, get_attr

if TYPE_CHECKING:
    from collections.abc import Mapping

_NAME = "dev_name"
#: Page field -> (element, the attributes that say which device it is).
_ELEMENTS: dict[str, tuple[str, tuple[str, ...]]] = {
    COREAUDIO_DEVICE: ("coreaudio", ("device", _NAME)),
    presetconf.NET_DEVICE: ("network", ("address", "device", _NAME)),
}

#: One device as the config file says it: its element's identifying attributes, the ones it sets.
Identity = dict[str, str]


def read_identity(xml: bytes, field: str) -> Identity:
    """Return the identity ``xml`` gives the device of page field ``field``; empty when it has no such element."""
    tag, attributes = _ELEMENTS[field]
    element = find_element(xml, tag)
    if element is None:
        return {}
    found = {attribute: get_attr(element.group(0), attribute) for attribute in attributes}
    return {attribute: value for attribute, value in found.items() if value is not None}


def picked_identity(field: str, value: str, label: str) -> Identity:
    """Return the identity of a device picked on the page: the option's ``value``, and its ``label`` as the name."""
    named = {_NAME: label} if label else {}
    if field == presetconf.NET_DEVICE:
        address, _, device = value.partition("/")
        return {"address": address, "device": device, **named}
    return {"device": value, **named}


def name_of(identity: Mapping[str, str]) -> str:
    """Return the device's name without the trailing spaces the daemon stores it with, empty when it has none."""
    return identity.get(_NAME, "").rstrip()
