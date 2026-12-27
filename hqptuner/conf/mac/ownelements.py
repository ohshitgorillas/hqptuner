"""The elements of a stored config a Mac daemon's own file cannot answer for: matrix profiles and speaker settings.

A load through the daemon's forms carries neither, so its file goes on holding those of whatever ran before. A save over
a stored config copies the file, and these put the stored config's own elements back into that copy, byte for byte.
"""

from __future__ import annotations

import re

from hqptuner.conf.xmledit import ROOT, attr_unescape, ensure_body, find_element, in_comment, lead_start

_SPEAKERS = "speakers"
_PROFILE = "matrix_profile"


def _spans(xml: bytes, tag: str) -> list[tuple[int, int]]:
    """Each live ``<tag>`` element of ``xml``, self-closing or not, with the newline and indentation in front of it."""
    name = tag.encode()
    element = re.compile(rb"<" + name + rb"\b(?:[^>]*/>|[^>]*>.*?</" + name + rb">)", re.DOTALL)
    return [(lead_start(xml, m.start()), m.end()) for m in element.finditer(xml) if not in_comment(xml, m.start())]


def _end_of(xml: bytes, parent: str) -> tuple[bytes, int]:
    """Return ``xml`` with a ``<parent>`` that can hold children, and where a last child goes."""
    xml, (_, opened) = ensure_body(xml, parent)
    return xml, lead_start(xml, xml.find(b"</" + parent.encode() + b">", opened))


def _with_own(xml: bytes, own: bytes, tag: str, parent: str) -> bytes:
    """Return ``xml`` with the ``<tag>`` elements of ``own`` in place of its own, the last in ``parent`` if it has none.

    A profile goes ahead of the ``<matrix>``, where the daemon keeps them.
    """
    kept = b"".join(own[start:end] for start, end in _spans(own, tag))
    replaced = _spans(xml, tag)
    matrix = find_element(xml, "matrix") if tag == _PROFILE else None
    if replaced:
        at = replaced[0][0]
        for start, end in reversed(replaced):
            xml = xml[:start] + xml[end:]
    elif not kept:
        return xml
    elif matrix is not None:
        at = lead_start(xml, matrix.start())
    else:
        xml, at = _end_of(xml, parent)
    return xml[:at] + kept + xml[at:]


def with_own_profiles(xml: bytes, own: bytes) -> bytes:
    """Return ``xml`` holding the saved matrix profiles of ``own`` and none of its own; no ``<matrix>`` is added."""
    return _with_own(xml, own, _PROFILE, "engine")


def with_own_speakers(xml: bytes, own: bytes) -> bytes:
    """Return ``xml`` holding the ``<speakers>`` of ``own``, or none where ``own`` has none."""
    return _with_own(xml, own, _SPEAKERS, ROOT)


def speakers_element(xml: bytes) -> str:
    """Return the ``<speakers>`` element of ``xml`` as text (readme §1.9), empty when it has none."""
    return "".join(xml[start:end].decode(errors="replace").strip() for start, end in _spans(xml, _SPEAKERS)[:1])


_DECIMAL = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)", re.ASCII)


def _number(value: str) -> float | str:
    """Return a written number as one, so that "-6" and "-6.0" are equal; anything else as it is written."""
    return float(value) if _DECIMAL.fullmatch(value) else value


def _settings(element: str) -> dict[str, tuple[float | str, ...]]:
    """Return the switch and each channel's level and distance of a ``<speakers>`` element, less what is off or zero."""
    found: dict[str, tuple[float | str, ...]] = {}
    for tag in re.findall(r"<speakers?\b[^>]*>", element):
        attrs = {name: attr_unescape(value) for name, value in re.findall(r'(\w+)="([^"]*)"', tag)}
        found[attrs.get("channel", "")] = tuple(
            _number(attrs.get(name, "0")) for name in ("enabled", "level", "distance")
        )
    return {channel: values for channel, values in found.items() if any(values)}


def same_speakers(one: str, other: str) -> bool:
    """Whether two ``<speakers>`` elements set the same, by value; one that is missing sets nothing."""
    return _settings(one) == _settings(other)
