"""The device limit check of the Station builder: the limits the station's device announces when the daemon connects.

The Connection check restarts the daemon on the station's backend and device, as the restore bracket writes them over
the running config, and reads the announcement the daemon logs on connecting to the device it opened
(``engine/devicecaps``: the log is the only source of a device's limits). The log is read once, forced, after the
restart is ready; no held text stands in for it. A log with no announcement for that device, or one naming another
device, answers ``None``: absence of evidence narrows nothing, and no limit is guessed.

The bracket puts back the backend and device it found and reads both back, whichever way the answer falls. The check
runs when tapped, whatever is playing: none is refused and none waits for idle.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from hqptuner.core.checks import checkbracket
from hqptuner.engine import devicecaps
from hqptuner.fields import query
from hqptuner.fields.model import Attr

if TYPE_CHECKING:
    from hqptuner.core.checks.checkbracket import Checked
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.engine.devicecaps import DeviceCaps

#: Characters a device name cannot carry into an attribute of the config file without breaking it.
_UNWRITABLE = re.compile(r'["<>&\x00-\x1f]')


class DeviceNotCheckableError(ValueError):
    """The backend names no device the check can write, or the device is empty or cannot be written into the config."""

    def __init__(self, backend: str, device: str) -> None:
        """Name the backend and device refused."""
        super().__init__(f"backend {backend!r} and device {device!r} cannot be checked for their limits")
        self.backend = backend
        self.device = device


def _device_field(backend: str, device: str) -> str:
    """Return the config field that names ``backend``'s device, or raise when the pair cannot be written as given.

    A backend whose device the config keeps through a codec (network) is not one the bracket can read back, and a
    USB or I2S station is never one.
    """
    field = query.device_field(backend)
    if field is None or not isinstance(query.located().get(field), Attr) or not device or _UNWRITABLE.search(device):
        raise DeviceNotCheckableError(backend, device)
    return field


async def connection(mgr: ConnectionManager, backend: str, device: str) -> Checked[DeviceCaps | None]:
    """Restart the daemon on ``backend`` and ``device`` and answer the PCM and DSD rates it announces, or ``None``.

    The daemon is left on the backend and device it ran before, and the readback beside the answer says so.
    """
    field = _device_field(backend, device)

    async def read() -> DeviceCaps | None:
        text = await mgr.log_reader.read(mgr.cfg.hqp_host, mgr.cfg.hqp_http_port, 0.0)
        return devicecaps.caps_for(text, device)

    return await checkbracket.run(mgr, {"backend": backend, field: device}, read)
