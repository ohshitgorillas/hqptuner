"""The output devices a write asked for, against the ones the daemon's ``/config`` page lists."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from hqptuner.conf import presetconf
from hqptuner.conf.mac.macform import COREAUDIO_DEVICE
from hqptuner.lanes.http.readback import UnfixableDevice

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.conf.httpforms import ConfigForm
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes.http.readback import Diff

_DEVICE_FIELDS = (presetconf.NET_DEVICE, COREAUDIO_DEVICE)


@dataclass(frozen=True)
class WantedDevice:
    """The output device one apply posts: its identity in the config file, and the name it is shown by."""

    identity: dict[str, str]
    name: str


def labels(form: ConfigForm | None, field: str) -> dict[str, str] | None:
    """Return the devices ``form`` lists for ``field``, value to label; None when there is no form to read.

    An absent form is treated as 'no evidence', never as 'gone'.
    """
    if form is None:
        return None
    control = next((f for f in form["fields"] if f.get("name") == field), None)
    return {o["value"]: o["label"] for o in (control or {}).get("options", [])}


def unlisted(form: ConfigForm | None, diff: Diff) -> dict[str, UnfixableDevice]:
    """Return the output devices ``diff`` wants that ``form`` does not list, by field."""
    gone: dict[str, UnfixableDevice] = {}
    for name in _DEVICE_FIELDS:
        listed = labels(form, name) if name in diff else None
        if listed is not None and diff[name]["want"] not in listed:
            gone[name] = UnfixableDevice(diff[name]["want"], sorted(value for value in listed if value))
    return gone


async def unfixable(mgr: ConnectionManager, diff: Diff) -> dict[str, UnfixableDevice]:
    """Report the output devices in ``diff`` that are no longer in the daemon's endpoint list, by field.

    The target endpoint is gone, and no restart brings it back. Everything else is correctable by retry. The
    endpoint list is re-read first: the write restarted the daemon, so the snapshot predates it, and the refresh
    keeps whatever it last had when the daemon does not answer.
    """
    if not diff.keys() & set(_DEVICE_FIELDS):
        return {}
    await mgr.refresh_http_forms()
    return unlisted(mgr.readings.config_form, diff)
