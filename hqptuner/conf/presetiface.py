"""What a preset load changes in the stored config: the host network interfaces, and settings the daemon lacks.

A preset is a whole-config snapshot, so it also carries the interface names set when it was
saved. Restored verbatim, those undo a later change to the interfaces, and a name that no
longer exists stops the daemon from starting.

It also carries the settings only a newer HQPlayer has (``presetconf.NEWER_DAEMON_MAP``). An older daemon is never sent
one, and its ``/config`` page is what says so: a page without the field. No page read is no evidence, so nothing counts
as lacking then. The stored preset keeps the setting, through every auto-save, for a return to the newer daemon.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hqptuner.conf import xmledit
from hqptuner.conf.presetconf import NEWER_DAEMON_MAP, read_config

if TYPE_CHECKING:
    from collections.abc import Iterable

    from hqptuner.conf.httpforms import ConfigForm

#: The attributes that name a host network interface: the UPnP renderer's (readme §1.4) and
#: the NAA discovery multicast's (readme §1.3.5).
INTERFACES: tuple[tuple[str, str], ...] = (("upnp", "interface"), ("network", "mcast_interface"))


def _set_interfaces(xml: bytes) -> dict[tuple[str, str], str]:
    """Return the interface attributes ``xml`` sets, keyed by element and attribute; one it leaves unset is absent."""
    found: dict[tuple[str, str], str] = {}
    for tag, attr in INTERFACES:
        m = xmledit.find_element(xml, tag)
        value = None if m is None else xmledit.get_attr(m.group(0), attr)
        if value is not None:
            found[(tag, attr)] = value
    return found


def keep_interfaces(preset_xml: bytes, running_xml: bytes) -> bytes:
    """Return ``preset_xml`` carrying the running config's interface attributes, every other byte untouched.

    An attribute the running config does not set is removed, so the daemon keeps applying its own default. Without a
    running config to read, the preset is returned as saved.
    """
    if not running_xml:
        return preset_xml
    running = _set_interfaces(running_xml)
    xml = preset_xml
    for tag, attr in INTERFACES:
        if (tag, attr) in running:
            xml = xmledit.edit_element(xml, tag, attr, running[(tag, attr)])
        elif (m := xmledit.find_element(xml, tag)) is not None:
            xml = xmledit.splice(xml, m.span(), xmledit.drop_attr(m.group(0), attr))
    return xml


def newer_settings(xml: bytes) -> dict[str, str]:
    """Return the settings ``xml`` holds that only a newer daemon has, field to value."""
    return {field: value for field, value in read_config(xml).items() if field in NEWER_DAEMON_MAP}


def lacking(fields: Iterable[str], page: ConfigForm | None) -> frozenset[str]:
    """Return which of ``fields`` are a newer daemon's settings that ``page`` lacks; none without a page to read."""
    if page is None:
        return frozenset()
    return frozenset(fields) & (NEWER_DAEMON_MAP.keys() - {control["name"] for control in page["fields"]})


def drop_lacking(xml: bytes, page: ConfigForm | None) -> bytes:
    """Return ``xml`` without the settings the daemon behind ``page`` lacks, every other byte untouched."""
    for field in lacking(newer_settings(xml), page):
        tag, attr = NEWER_DAEMON_MAP[field]
        if (m := xmledit.find_element(xml, tag)) is not None:
            xml = xmledit.splice(xml, m.span(), xmledit.drop_attr(m.group(0), attr))
    return xml


def keep_lacking(xml: bytes, stored_xml: bytes, page: ConfigForm | None) -> bytes:
    """Return ``xml`` with the settings ``stored_xml`` holds and the daemon behind ``page`` lacks, as stored there."""
    held = newer_settings(stored_xml)
    for field in lacking(held, page):
        xml = xmledit.edit_element(xml, *NEWER_DAEMON_MAP[field], held[field])
    return xml
