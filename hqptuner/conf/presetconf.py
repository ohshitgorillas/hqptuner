"""Surgical full-config editing for a preset snapshot's config XML.

Sibling of ``engineconf`` (which edits only the ``<engine>`` tag). Where the
form lane (``POST /config`` + ``POST /matrix``) rebuilds the whole form from the
daemon's *current* working state — so any drift already in that state rides
through — this edits the preset's own **snapshot XML** and pushes it via
``POST /restore``. Only the settings the user actually changed are touched; every
other setting is byte-preserved straight from the snapshot, so a stray crossfeed
or a rebound device cannot survive an apply. The snapshot XML is the whole
package (device, filters, volume, and the ``<post_process>`` plugins) in one
file — no two-form round-trip.

``FIELD_MAP`` was derived empirically (value-correlation of a live ``GET /config``
form against a real snapshot on 6.0.4), then completed against the daemon manual
(``hqplayerd-readme.txt``) and a live config dump — every form field has a
verified XML location, so nothing is refused-because-ungrounded. The five that the
value-correlation alone could not place (their attribute sat at default/absent in
that snapshot) are grounded here from the manual: ``idle_time`` → ``<engine
idle_time>``, DoP → ``<alsa|network pack_sdm>``, and the fixed-volume pair onto the
top-level ``<fixed>`` element (below).

An edit whose target element/plugin is absent from a snapshot **creates** that
target at its schema position (``xmledit.PARENT``) carrying only the attribute the
user set. hqplayerd writes only the elements it has had reason to write, and fills
none of them back in on load — so a config that never had loudness configured has
no ``<plugin type="loudness">``, and a write path that could only edit what already
existed simply could not reach that half of its own form.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING

from hqptuner.audit import AuditLog
from hqptuner.conf import xmledit
from hqptuner.conf.fixedvol import (
    FIXED_ENABLED,
    FIXED_LEVEL,
    any_fixed_level,
    find_active_fixed,
    fixed_level_of,
    reconcile_fixed,
)
from hqptuner.conf.matrixconf import (
    MATRIX_PIPELINES,
    PLUGIN_MAP,
    materialize_profile,
    read_pipelines,
    replace_pipelines,
)
from hqptuner.conf.matrixpayload import parse_delete, parse_save
from hqptuner.conf.matrixprofiles import (
    MATRIX_PROFILE_DELETE,
    MATRIX_PROFILE_SAVE,
    MATRIX_PROFILES,
    backfill_profile_chains,
    delete_profile,
    profile_names,
    read_profiles,
    write_profile,
)
from hqptuner.conf.xmledit import GroundingError, edit_element, edit_plugin, find_element, find_plugin, get_attr

if TYPE_CHECKING:
    from collections.abc import Mapping

    from hqptuner.conf.httpforms import ConfigForm, FormField, MatrixForm


class FieldEditFailedError(GroundingError):
    """A grounded edit failed, naming the setting whose edit it was rather than the element it touched."""

    def __init__(self, *, field: str, error: GroundingError) -> None:
        """Render the wording naming the failing setting and the underlying grounding failure."""
        super().__init__(f"{field}: {error}")


class UnknownFieldError(GroundingError):
    """A staged edit named a config field this module has no route for."""

    def __init__(self, *, field: str) -> None:
        """Render the wording naming the unrouted field."""
        super().__init__(f"unknown config field: {field!r}")


# form field name -> (element tag, attribute). Every tag here occurs once in a
# snapshot; multi-instance <plugin> lives in PLUGIN_MAP, keyed by its type attr.
FIELD_MAP: dict[str, tuple[str, str]] = {
    "title": ("title", "value"),
    "backend": ("output", "type"),
    "mode": ("mode", "value"),
    # PCM chain
    "filter": ("pcm", "filter"),
    "filter1x": ("pcm", "filter1x"),
    "dither": ("pcm", "dither"),
    "samplerate": ("pcm", "samplerate"),
    # SDM chain
    "oversampling": ("sdm", "oversampling"),
    "oversampling1x": ("sdm", "oversampling1x"),
    "modulator": ("sdm", "modulator"),
    "bitrate": ("sdm", "bitrate"),
    # default rates / startup volume
    "defaults_samplerate": ("defaults", "samplerate"),
    "defaults_bitrate": ("defaults", "bitrate"),
    "defaults_volume": ("defaults", "volume"),
    # ALSA backend section
    "alsa_device": ("alsa", "device"),
    "alsa_bits": ("alsa", "dac_bits"),
    "alsa_period": ("alsa", "period_time"),
    "alsa_offset": ("alsa", "channel_offset"),
    "alsa_anydsd": ("alsa", "any_dsd"),
    "alsa_dop": ("alsa", "pack_sdm"),  # readme §1.3.2: pack_sdm 0=None, 1=DoP v1.1
    # Network backend section (net_device is special — see NET_DEVICE)
    "net_bits": ("network", "dac_bits"),
    "net_period": ("network", "period_time"),
    "net_anydsd": ("network", "any_dsd"),
    "net_ipv6": ("network", "ipv6"),
    "net_dop": ("network", "pack_sdm"),  # readme §1.3.5: pack_sdm 0=None, 1=DoP v1.1
    # engine (name drift: integrator->sdm_integrator, pcm_conversion->pdm_conv,
    # noise_filter->pdm_filt, alsa_offset->channel_offset handled above)
    "auto_family": ("engine", "auto_family"),
    "idle_time": ("engine", "idle_time"),  # readme §1.3: engine idle-hold, in ms
    "channels": ("engine", "channels"),
    "fft_size": ("engine", "fft_size"),
    "pipelines": ("engine", "pipelines"),
    "direct_sdm": ("engine", "direct_sdm"),
    "dsd_6db": ("engine", "dsd_6db"),
    "integrator": ("engine", "sdm_integrator"),
    "sdm_conversion": ("engine", "sdm_conversion"),
    "pcm_conversion": ("engine", "pdm_conv"),
    "noise_filter": ("engine", "pdm_filt"),
    "gain_comp": ("engine", "gain_comp"),
    "playlist_album_gain": ("engine", "playlist_album_gain"),
    "pre_before_meter": ("engine", "pre_before_meter"),
    "quick_pause": ("engine", "quick_pause"),
    "short_buffer": ("engine", "short_buffer"),
    "volume_max": ("engine", "volume_max"),
    "volume_min": ("engine", "volume_min"),
    "volume_fixed": ("engine", "volume_fixed"),
    "adaptive_volume": ("engine", "volume_adaptive"),
    # matrix processing — the carrier element for the <post_process> plugin chain
    # and the pipeline table (pipelines themselves ride MATRIX_PIPELINES below)
    "matrix_enabled": ("matrix", "enabled"),
    "matrix_engine": ("matrix", "engine"),
    "matrix_expand_hf": ("matrix", "expand_hf"),
    "matrix_iir2fir": ("matrix", "iir2fir"),
    "matrix_ringlimit": ("matrix", "ringlimit"),
    # logging / upnp
    "log_enabled": ("log", "enabled"),
    "log_file": ("log", "file"),
    "upnp_freewheel": ("upnp", "freewheel"),
}

# A Windows daemon's two local backends: the ALSA section's six settings, once
# per backend, each on an element named for it. Apart from FIELD_MAP because a
# Linux daemon's form carries none of them.
_LOCAL_BACKEND_ATTRS = {
    "device": "device",
    "bits": "dac_bits",
    "period": "period_time",
    "offset": "channel_offset",
    "anydsd": "any_dsd",
    "dop": "pack_sdm",
}
LOCAL_BACKEND_MAP: dict[str, tuple[str, str]] = {
    f"{tag}_{suffix}": (tag, attr) for tag in ("asio", "wasapi") for suffix, attr in _LOCAL_BACKEND_ATTRS.items()
}
#: The settings only a newer daemon's page has. A page without the field is a daemon that must not be sent it.
NEWER_DAEMON_MAP: dict[str, tuple[str, str]] = {"sdm_nocleanup": ("engine", "sdm_nocleanup")}  # readme §1.2, 6.3
_ATTRIBUTE_MAP = {**FIELD_MAP, **LOCAL_BACKEND_MAP, **NEWER_DAEMON_MAP}

# PLUGIN_MAP (<post_process><plugin type="X">) is imported from matrixconf and
# re-exported here, where ``_route`` and ``read_config`` read it.

# net_device fuses two XML attributes: value "S26/hw:CARD=Output,DEV=0" splits on
# the first "/" into <network address="S26" device="hw:CARD=Output,DEV=0">.
NET_DEVICE = "net_device"

#: ``target`` of a profile write that lands in the running config rather than in
#: a stored preset — the fan-out uses ``preset:<name>`` (``presets/presetops``).
CONFIG_TARGET = "config"


def audit_profile_write(audit: AuditLog, xml: bytes, value: str, target: str) -> None:
    """Record a ``<matrix_profile>`` save against the XML it is about to edit.

    The element writers are pure XML with no audit side effect, so each place a
    profile lands, the running config or a stored preset, emits its own record
    with its own pre-edit bytes. Parses ``value`` with the same validator the writer uses, so the audit record
    and the write see one payload.
    """
    payload = parse_save(value)
    audit.profile_write(payload.name, json.dumps(payload.rows), target, replaced=payload.name in profile_names(xml))


def audit_profile_delete(audit: AuditLog, xml: bytes, name: str, target: str) -> None:
    """Record a ``<matrix_profile>`` delete against the XML it is about to edit."""
    audit.profile_delete(name, target, found=name in profile_names(xml))


def _apply_one(xml: bytes, field: str, value: str) -> bytes:
    """Route one staged edit to its grounded XML location, naming the SETTING in any refusal.

    The locator can only say which element it could not find, and "the alsa element is absent" does not tell a user
    which of the four things they just changed is the one that cannot be written.
    """
    try:
        return _route(xml, field, value)
    except GroundingError as exc:
        raise FieldEditFailedError(field=field, error=exc) from exc


def _clear_ringlimit(xml: bytes) -> bytes:
    """Return ``xml`` with ``ringlimit`` removed from the live ``<matrix>``, so it is never written empty."""
    m = find_element(xml, "matrix")
    if m is None:
        return xml
    return xmledit.splice(xml, m.span(), xmledit.drop_attr(m.group(0), "ringlimit"))


def _route(xml: bytes, field: str, value: str) -> bytes:
    if field == "matrix_ringlimit" and not value:
        return _clear_ringlimit(xml)
    if field == NET_DEVICE:
        address, _, device = value.partition("/")
        xml = edit_element(xml, "network", "address", address)
        return edit_element(xml, "network", "device", device)
    if field in PLUGIN_MAP:
        return edit_plugin(xml, *PLUGIN_MAP[field], value)
    if field in _ATTRIBUTE_MAP:
        return edit_element(xml, *_ATTRIBUTE_MAP[field], value)
    raise UnknownFieldError(field=field)


def _pop_profile_edits(remaining: dict[str, str]) -> dict[str, str]:
    """Take the saved-profile verbs out of the edit set.

    Separate from applying them because they are applied LAST and the field loop refuses any key it does not
    recognize — leaving them in place would raise "unknown config field".
    """
    return {k: remaining.pop(k) for k in (MATRIX_PROFILE_DELETE, MATRIX_PROFILE_SAVE) if k in remaining}


def _apply_profile_edits(xml: bytes, verbs: dict[str, str], audit: AuditLog) -> bytes:
    """Apply the saved-profile verbs, delete before save.

    Staging holds at most one of each, and the pair co-occurs only as a rename — drop the old name, write the new
    one — where saving first would delete what was just written.
    """
    # Both audit flags are questions about the config as it stood, not about the
    # half-edited bytes a rename leaves between the delete and the save.
    before = xml
    if MATRIX_PROFILE_DELETE in verbs:
        name, _ = parse_delete(verbs[MATRIX_PROFILE_DELETE])
        audit_profile_delete(audit, before, name, CONFIG_TARGET)
        xml = delete_profile(xml, name)
    if MATRIX_PROFILE_SAVE in verbs:
        audit_profile_write(audit, before, verbs[MATRIX_PROFILE_SAVE], CONFIG_TARGET)
        xml = write_profile(xml, verbs[MATRIX_PROFILE_SAVE])
    return xml


def _profile_to_materialize(edits: dict[str, str], profile: str | None) -> str | None:
    """Return the profile whose matrix this apply should install as the live one.

    ``None`` when nothing is active, and ``None`` too when this very apply deletes it, since a matrix about to be
    removed is not one to adopt.
    """
    if not profile or MATRIX_PROFILE_DELETE not in edits:
        return profile
    return None if parse_delete(edits[MATRIX_PROFILE_DELETE])[0] == profile else profile


def apply_edits(xml: bytes, edits: dict[str, str], audit: AuditLog | None = None, profile: str | None = None) -> bytes:
    """Return ``xml`` with each staged form-field edit applied surgically.

    Every form field has a grounded location; when the snapshot lacks the target
    element or plugin it is created there, carrying only the attribute being set.
    All other bytes of the snapshot are preserved exactly.

    ``audit`` arrives from the caller rather than a module-level handle so this
    module stays independent of manager state; omitted, the profile verbs record
    nothing.

    ``profile`` names the matrix profile the running engine is on. Its rows and
    its post-process chain are installed as the LIVE matrix before any edit is
    applied, so the config the daemon restarts onto is the matrix the user was
    listening to — the selected profile is runtime-only state that no restart
    survives, and this is the only form of it the config file can hold. The
    staged edits then land on that matrix like any other.
    """
    remaining = dict(edits)
    # FIRST, ahead of the materialize below: a profile carrying no chain, materialized,
    # would install an empty chain over the live matrix before there was anything left
    # to copy from. Backfilling first gives it the chain the user is running, which
    # materialize then puts back where it came from.
    xml = backfill_profile_chains(xml)
    adopt = _profile_to_materialize(edits, profile)
    if adopt:
        xml = materialize_profile(xml, adopt)
    profile_verbs = _pop_profile_edits(remaining)
    fixed_edits = {k: remaining.pop(k) for k in (FIXED_ENABLED, FIXED_LEVEL) if k in remaining}
    if fixed_edits:
        xml = reconcile_fixed(xml, fixed_edits)
    if MATRIX_PIPELINES in remaining:
        xml = replace_pipelines(xml, remaining.pop(MATRIX_PIPELINES))
    # The matrix switch is the user's. <post_process> lives INSIDE <matrix>, so a
    # plugin under a bypassed matrix is inert (readme §1.11 / §1.11.2) — but that
    # is a fact to TELL the user, not to act on behind them: matrix also carries
    # channel routing, and the UI grays the whole chain and names the reason while
    # the engine is bypassed (store/schema.js matrixBypassed).
    for field, value in remaining.items():
        xml = _apply_one(xml, field, value)
    # LAST: a save copies the live <post_process> chain, so it has to run after
    # this apply's own plugin edits — otherwise engaging correction and saving a
    # profile in one apply stores the correction the user just turned OFF.
    return _apply_profile_edits(xml, profile_verbs, audit if audit is not None else AuditLog(None))


def _read_attr(xml: bytes, tag_name: str, attr: str) -> str | None:
    m = find_element(xml, tag_name)
    return get_attr(m.group(0), attr) if m is not None else None


def _read_plugin_attr(xml: bytes, plugin_type: str, attr: str) -> str | None:
    m = find_plugin(xml, plugin_type)
    return get_attr(m.group(0), attr) if m is not None else None


def read_config(xml: bytes) -> dict[str, str]:
    """Read the grounded config fields declared by a snapshot XML, in form-field terms.

    This is the authority the verify/correct step diffs realized state against. Absent attributes are omitted.
    ``net_device`` is recombined as ``address/device``.
    """
    return dict(_cached_config(xml))


# A readback pass reads the same file again until the daemon has settled, so a file's fields are read once and each
# caller gets a copy. The bound covers one apply's snapshot, intended and running files beside a few stored presets.
@lru_cache(maxsize=16)
def _cached_config(xml: bytes) -> dict[str, str]:
    found = {field: _read_attr(xml, *place) for field, place in _ATTRIBUTE_MAP.items()}
    found |= {field: _read_plugin_attr(xml, *place) for field, place in PLUGIN_MAP.items()}
    return {field: value for field, value in found.items() if value is not None} | _read_special(xml)


def _read_special(xml: bytes) -> dict[str, str]:
    """Read the fields that don't fit the one-tag-one-attr maps.

    Those are the fused net_device, the atomic pipeline set, and presence-means-enabled fixed volume.
    """
    out: dict[str, str] = {}
    address = _read_attr(xml, "network", "address")
    device = _read_attr(xml, "network", "device")
    if address is not None and device is not None:
        out[NET_DEVICE] = f"{address}/{device}"
    pipelines = read_pipelines(xml)
    if pipelines is not None:
        out[MATRIX_PIPELINES] = pipelines
    # saved profiles: the readback that proves a staged save or delete reached the
    # config file, since the daemon never writes the element itself
    out[MATRIX_PROFILES] = read_profiles(xml)
    # fixed volume: presence of the top-level <fixed> element is the "enabled" flag
    active_fixed = find_active_fixed(xml)
    out[FIXED_ENABLED] = "1" if active_fixed is not None else "0"
    # The LEVEL is reported whether or not the feature is on: when it is off the
    # level lives in the commented line (fixedvol's remember step), and that parked
    # number is the user's, where the daemon's form only ever offers its own.
    # Omitting it here is what let the box fall back to the form and read as
    # "reverted".
    level = fixed_level_of(active_fixed.group(0)) if active_fixed is not None else any_fixed_level(xml)
    if level is not None:
        out[FIXED_LEVEL] = level
    return out


@dataclass(frozen=True)
class ChoiceCheck:
    """``check_choices``'s answer.

    ``refused`` names the staged fields whose value their page does not offer; ``not_loaded`` names those whose page
    is not loaded yet, so there is nothing to check them against.
    """

    refused: tuple[str, ...]
    not_loaded: tuple[str, ...]


#: A checkbox lists no options and submits ``1``. ``0`` and ``1`` are the two encodings the restore lane writes.
_FLAG_CHOICES = frozenset({"0", "1"})
#: ``volume_fixed`` is a bare checkbox on the daemon's page, but its XML domain is 0, 1 and 2 (Optimal ISO at -6 dB).
_ISO_CHOICES = frozenset({"0", "1", "2"})
#: Staged field -> the name its control carries on the ``/matrix`` page: the attribute for the matrix element's own
#: fields, the field's own name for a post-process plugin's. Every other staged field is read on ``/config``.
MATRIX_PAGE_NAME = {
    **{field: attr for field, (tag, attr) in FIELD_MAP.items() if tag == "matrix"},
    **{field: field for field in PLUGIN_MAP},
}


def _choices_of(field: str, control: FormField) -> frozenset[str] | None:
    """Return the values a page control offers: a select's options, a checkbox's flags, else None (free input)."""
    options = control.get("options")
    if options is not None:
        return frozenset(option["value"] for option in options)
    if control["type"] == "checkbox":
        return _ISO_CHOICES if field == "volume_fixed" else _FLAG_CHOICES
    return None


def check_choices(
    config_form: ConfigForm | None, matrix_form: MatrixForm | None, values: Mapping[str, str]
) -> ChoiceCheck:
    """Say which staged ``values`` fall outside their page's choices, and which have no loaded page to check against.

    The polled ``/config`` and ``/matrix`` forms are ``None`` until read. A number or text input, and a field the
    loaded page does not render, offers no choices and is never refused; it is only escaped when written.
    """
    refused: list[str] = []
    not_loaded: list[str] = []
    for field, value in values.items():
        name = MATRIX_PAGE_NAME.get(field)
        form = config_form if name is None else matrix_form
        if form is None:
            not_loaded.append(field)
            continue
        control = next((c for c in form["fields"] if c["name"] == (name or field)), None)
        choices = None if control is None else _choices_of(field, control)
        if choices is not None and value not in choices:
            refused.append(field)
    return ChoiceCheck(refused=tuple(refused), not_loaded=tuple(not_loaded))
