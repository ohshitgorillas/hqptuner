r"""Byte-faithful primitives for editing hqplayerd's config XML in place.

Two axes — element vs plugin, read vs write — are four operations built from
two locators and two attribute primitives, not four hand-written regex pairs.
The open-tag and
attribute patterns are spelled ONCE here; retyping ``rb"<TAG\b[^>]*?/?>"`` per
call site is how one copy quietly stops matching a self-closing tag while its
siblings still do.

Nothing here parses XML properly, and that is deliberate: a full re-serialize
(lxml/ElementTree) reorders attributes and drops formatting, which is not a
thing to do to a live production config. Every edit replaces exactly the bytes
of one open tag.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator


class GroundingError(ValueError):
    """An edit that cannot be placed in this snapshot at all.

    An absent target is created instead (see ``PARENT``), not raised as this error.
    This error covers the cases with no defensible answer: a snapshot with no root
    element, a tag with no known schema position, an unknown form field, a
    malformed value.

    Lives here, at the bottom of the layering, because both editing modules raise
    it and the locators are shared. Message text is user-facing (it reaches the
    pending bar) and must therefore carry no angle-bracketed token: a browser —
    or a chat client the user pastes into — eats ``<alsa>`` as markup and leaves
    the reader the half of the sentence that says nothing.

    Because that text is user-facing it is also rewordable at any time, so it is
    the wrong thing for a caller to branch on. ``code`` names which check
    rejected the edit and is stable across any rewording; it is empty for the
    raises that have not been given one.
    """

    def __init__(self, message: str, *, code: str = "") -> None:
        """Carry the user-facing message, and the stable code naming which check rejected the edit."""
        super().__init__(message)
        self.code = code


class MalformedElementTagError(GroundingError):
    """A byte string that does not open with a recognizable element tag."""

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("malformed element tag")


class NoRootElementError(GroundingError):
    """This snapshot carries no ``<hqplayerd>`` root element at all."""

    def __init__(self) -> None:
        """Render the fixed wording; this template carries no interpolated fact."""
        super().__init__("this snapshot has no hqplayerd root element", code="no-root")


class NoKnownPlaceError(GroundingError):
    """The named element has no known schema position to be created at."""

    def __init__(self, *, tag: str) -> None:
        """Render the wording naming the element with no known place."""
        super().__init__(f"there is no known place in the config for the {tag} element", code="no-place")


ROOT = "hqplayerd"

# Where each element hqptuner writes sits in hqplayerd's config tree, transcribed
# from a live 6.0.4 config (/etc/hqplayer/hqplayerd.xml) and the daemon readme.
#
# This map exists because hqplayerd writes only what it has had reason to write:
# a config that never had loudness configured carries no <plugin type="loudness">,
# and one that never had matrix processing on carries no <matrix> body. The daemon
# fills none of it back in on load — it just runs with its documented defaults. So
# a write path that can only edit what already exists cannot reach roughly half
# of its own form on a config like that.
PARENT: dict[str, str] = {
    "title": ROOT,
    "output": ROOT,
    "mode": ROOT,
    "pcm": ROOT,
    "sdm": ROOT,
    "log": ROOT,
    "upnp": ROOT,
    "engine": ROOT,
    "defaults": "engine",
    "alsa": "engine",
    "asio": "engine",
    "wasapi": "engine",
    "network": "engine",
    "matrix": "engine",
    "post_process": "matrix",
}


def open_tag_re(tag_name: str) -> re.Pattern[bytes]:
    """Match an element's open tag, self-closing or not."""
    return re.compile(rb"<" + re.escape(tag_name.encode()) + rb"\b[^>]*?/?>")


def attr_re(attr: str) -> re.Pattern[bytes]:
    """Match ``attr="value"`` within an open tag, capturing the value."""
    return re.compile(rb"\b" + re.escape(attr.encode()) + rb'="([^"]*)"')


def in_comment(xml: bytes, pos: int) -> bool:
    """Report whether byte offset ``pos`` sits inside an XML ``<!-- -->`` comment."""
    return xml.rfind(b"<!--", 0, pos) > xml.rfind(b"-->", 0, pos)


#: A whole stored ``<matrix_profile>`` element (readme §1.12), self-closing or
#: not. A profile is a stored matrix, so it carries ``<pipeline>`` rows and a
#: ``<post_process>`` chain of its own — elements that share their tag names
#: with the live matrix's.
_STORED_PROFILE_RE = re.compile(
    rb"<matrix_profile\b(?:[^>]*/>|[^>]*>.*?</matrix_profile>)",
    re.DOTALL,
)


# Reading one config looks up dozens of elements in the same bytes, and each lookup needs these spans. The bound covers
# the few versions of a config one apply holds at a time; the spans are immutable, so callers share them.
@lru_cache(maxsize=8)
def _stored_profile_spans(xml: bytes) -> tuple[tuple[int, int], ...]:
    return tuple(m.span() for m in _STORED_PROFILE_RE.finditer(xml))


def live_tags(xml: bytes, tag_name: str) -> Iterator[re.Match[bytes]]:
    """Every live ``<tag_name ...>`` open tag in the document.

    Live means NOT inside an XML comment and NOT inside a stored
    ``<matrix_profile>``.

    hqplayerd parks superseded elements in comments and leaves them ABOVE the
    live one (a real config carries a commented ``<alsa .../>`` from a previous
    device). A first-match locator lands in that comment: the read reports a dead
    device, the write edits dead bytes, and since the readback re-reads the same
    comment the apply verifies as converged while nothing changed.

    A stored profile is the same trap without the comment. Profiles are written
    AHEAD of ``<matrix>``, so once one carries its own ``<post_process>`` the
    first live ``<plugin>`` in the document belongs to the profile, not to the
    matrix that is playing — every plugin read and every plugin write would land
    in the stored copy.
    """
    spans = _stored_profile_spans(xml)
    return (
        m
        for m in open_tag_re(tag_name).finditer(xml)
        if not in_comment(xml, m.start()) and not any(s <= m.start() < e for s, e in spans)
    )


def find_element(xml: bytes, tag_name: str) -> re.Match[bytes] | None:
    """Find the single live ``<tag_name ...>`` open tag."""
    return next(live_tags(xml, tag_name), None)


def find_plugin(xml: bytes, plugin_type: str) -> re.Match[bytes] | None:
    """Find the live ``<plugin type="plugin_type" ...>`` open tag inside ``<post_process>``.

    There are several plugins; match by type.
    """
    needle = f'type="{plugin_type}"'.encode()
    return next((m for m in live_tags(xml, "plugin") if needle in m.group(0)), None)


# minimal XML attribute escaping for the process string (order matters on unescape)
# ``&apos;`` is in the table because the DAEMON writes it: an apostrophe in a
# process string or a profile name comes back as the entity, and a table that
# cannot unescape it reads the literal "&apos;" as the value — which then never
# matches what was written, so the apply can never converge.
_ATTR_ESCAPES = (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;"), ("'", "&apos;"))


def attr_escape(value: str) -> str:
    """Escape ``value`` for a double-quoted XML attribute, ampersand first so the later entities survive."""
    for ch, ent in _ATTR_ESCAPES:
        value = value.replace(ch, ent)
    return value


def attr_unescape(value: str) -> str:
    """Turn XML attribute entities back into their characters — ``attr_escape`` inverted, ampersand last."""
    for ch, ent in reversed(_ATTR_ESCAPES):
        value = value.replace(ent, ch)
    return value


# XML 1.0's Char production leaves out the surrogates and these two noncharacters, so the file cannot hold one.
_SURROGATES = range(0xD800, 0xE000)
_NONCHARACTERS = (0xFFFE, 0xFFFF)
# Below this code point a character is a control character: the file cannot hold one that is not tab, line feed or
# carriage return, and an XML parser reads those three back as spaces.
_FIRST_PRINTABLE = 0x20


def attr_cannot_carry(value: str) -> bool:
    """Return whether ``value`` holds a character an XML attribute cannot carry back unchanged, escaped or not."""
    return any(ord(c) < _FIRST_PRINTABLE or ord(c) in _SURROGATES or ord(c) in _NONCHARACTERS for c in value)


def get_attr(tag: bytes, attr: str) -> str | None:
    """Read ``attr`` off an element's open-tag bytes, entities turned back into characters; None when absent."""
    m = attr_re(attr).search(tag)
    return attr_unescape(m.group(1).decode()) if m else None


def set_attr(tag: bytes, attr: str, value: str) -> bytes:
    """Set ``attr="value"`` on an element's open-tag bytes.

    ``value`` is the character string and is escaped here, so no value can close the attribute.
    Replaces in place when present, inserting right after the tag name otherwise.
    Byte-faithful: nothing else in the tag moves.
    """
    replacement = f'{attr}="{attr_escape(value)}"'.encode()
    pat = attr_re(attr)
    if pat.search(tag):
        # a function replacement, never the bytes directly: re.sub reads escapes
        # (\1, \g<n>, \\) out of a template, and a config value legitimately
        # carries backslashes — a Windows-style log path would be corrupted or
        # raise "bad escape" mid-apply
        return pat.sub(lambda _: replacement, tag, count=1)
    name = re.match(rb"<[\w:.-]+", tag)
    if name is None:  # not an open tag — unreachable for the tags we match
        raise MalformedElementTagError()
    cut = name.end()
    return tag[:cut] + b" " + replacement + tag[cut:]


def drop_attr(tag: bytes, attr: str) -> bytes:
    """Remove ``attr="value"`` and the whitespace before it from an element's open-tag bytes; unchanged when absent."""
    for m in attr_re(attr).finditer(tag):
        start = m.start()
        if not tag[start - 1 : start].isspace():
            continue
        while start > 0 and tag[start - 1 : start].isspace():
            start -= 1
        return tag[:start] + tag[m.end() :]
    return tag


def lead_start(xml: bytes, pos: int) -> int:
    """Offset where the indentation and the one newline in front of the element at ``pos`` begin.

    Taking them with the element is what stops a delete leaving a blank line. The search for an element starts on its
    own literal, so this walk back is the only work the leading whitespace costs.
    """
    start = pos
    while start > 0 and xml[start - 1 : start] in (b" ", b"\t"):
        start -= 1
    if start > 0 and xml[start - 1 : start] == b"\n":
        start -= 1
    return start


def strip_with_lead(pattern: re.Pattern[bytes], xml: bytes) -> bytes:
    """Remove every match of ``pattern`` together with the newline and indentation in front of it."""
    parts: list[bytes] = []
    done = 0
    for m in pattern.finditer(xml):
        parts.append(xml[done : lead_start(xml, m.start())])
        done = m.end()
    parts.append(xml[done:])
    return b"".join(parts)


def splice(xml: bytes, span: tuple[int, int], tag: bytes) -> bytes:
    """Replace the open tag at ``span`` with ``tag``; every other byte preserved."""
    start, end = span
    return xml[:start] + tag + xml[end:]


def line_lead(xml: bytes, at: int) -> bytes:
    """Return the indentation of the line byte offset ``at`` sits on.

    Empty when that line holds anything but whitespace before ``at`` (a
    single-line config).
    """
    start = xml.rfind(b"\n", 0, at) + 1
    lead = xml[start:at]
    return lead if lead.strip() == b"" else b""


def _insert_child(
    xml: bytes, parent_span: tuple[int, int], parent_tag: str, child: bytes
) -> tuple[bytes, tuple[int, int]]:
    """Append ``child`` as the last child of ``parent_tag``, whose own open-tag span the caller already holds.

    The child is indented one level in from the parent's own line. Returns the edited xml and the byte
    span ``child`` now occupies in it — computed, not searched for, since we just placed those exact bytes.

    Last, not first: appending never splits a run the daemon wrote, and for the
    elements that actually go missing — ``matrix``, ``post_process``, a
    ``plugin`` — last IS where 6.0.4 puts them.
    """
    parent_start, parent_end = parent_span
    close = xml.find(b"</" + parent_tag.encode() + b">", parent_end)
    bol = xml.rfind(b"\n", 0, close) + 1
    # when the closing tag sits on its own line, go in ahead of that line's break
    # so the child lands inside the body rather than wedged against `</parent>`
    at = bol - 1 if bol and xml[bol:close].strip() == b"" else close
    lead = line_lead(xml, parent_start) + b"\t"
    edited = xml[:at] + b"\n" + lead + child + xml[at:]
    start = at + 1 + len(lead)
    return edited, (start, start + len(child))


def ensure_element(xml: bytes, tag_name: str) -> tuple[bytes, tuple[int, int]]:
    """Return ``xml`` guaranteed to hold a live ``<tag_name>``, and that element's byte span.

    The element — and any missing ancestor — is created at its schema position.

    The created element carries NO attributes. Every attribute hqplayerd omits is
    one it is already applying its own documented default for, so authoring a
    "complete" element would silently overwrite the user's daemon-side settings
    with our idea of them. Only the attribute the user actually set gets written,
    by the caller, immediately after.
    """
    m = find_element(xml, tag_name)
    if m is not None:
        return xml, m.span()
    if tag_name == ROOT:
        raise NoRootElementError()
    parent = PARENT.get(tag_name)
    if parent is None:
        raise NoKnownPlaceError(tag=tag_name)
    xml, parent_span = ensure_body(xml, parent)
    return _insert_child(xml, parent_span, parent, b"<" + tag_name.encode() + b"/>")


def ensure_body(xml: bytes, tag_name: str) -> tuple[bytes, tuple[int, int]]:
    """As ``ensure_element``, and additionally give ``<tag_name>`` a body.

    A self-closing ``<tag_name/>`` is expanded into an open/close pair so
    children can be placed in it.
    """
    xml, span = ensure_element(xml, tag_name)
    start, end = span
    tag = xml[start:end]
    if not tag.endswith(b"/>"):
        return xml, span
    open_tag = tag[:-2] + b">"
    close_tag = b"</" + tag_name.encode() + b">"
    edited = splice(xml, span, open_tag + close_tag)
    return edited, (start, start + len(open_tag))


def ensure_plugin(xml: bytes, plugin_type: str) -> tuple[bytes, tuple[int, int]]:
    """Return ``xml`` guaranteed to hold ``<plugin type="plugin_type">``, and that plugin's byte span.

    The plugin — and ``<post_process>``, and ``<matrix>`` — is created when absent.
    """
    m = find_plugin(xml, plugin_type)
    if m is not None:
        return xml, m.span()
    xml, post_span = ensure_body(xml, "post_process")
    return _insert_child(xml, post_span, "post_process", f'<plugin type="{plugin_type}"/>'.encode())


def edit_element(xml: bytes, tag_name: str, attr: str, value: str) -> bytes:
    """Apply one attribute edit to the single ``<tag_name ...>`` element.

    The element is created at its schema position when the snapshot lacks it.
    """
    xml, span = ensure_element(xml, tag_name)
    start, end = span
    return splice(xml, span, set_attr(xml[start:end], attr, value))


def edit_plugin(xml: bytes, plugin_type: str, attr: str, value: str) -> bytes:
    """Apply one attribute edit to the ``<plugin type="plugin_type" ...>``.

    The plugin (and its container) is created when the snapshot lacks it.
    """
    xml, span = ensure_plugin(xml, plugin_type)
    start, end = span
    return splice(xml, span, set_attr(xml[start:end], attr, value))
