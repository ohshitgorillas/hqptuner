"""The output devices the Mac tests play through: each by id and name, the configs that name them, and how a report
says HQPlayer put one in place of another.

``hqplayerd-mac-6.3.2-after.xml`` is what the captured save left: ``coreaudio`` device 110 in place of 114, and an
empty network address and device.
"""

import dataclasses

from fake_mac_http import AFTER_XML
from mac_rig import saved

from hqptuner.core.applyops import EngineApplyResult
from hqptuner.lanes.http.restore import RestoreResult

#: A ``coreaudio`` device by id and name, as a config's ``coreaudio`` element says them.
Device = tuple[str, str]

#: The captured config's own device.
OWN: Device = ("114", "Shanling M8 ")
TEAMS: Device = ("69", "Microsoft Teams Audio")
SPEAKERS: Device = ("83", "MacBook Pro Speakers")
#: The device the captured save put in the place of ``OWN``.
IPHONE: Device = ("110", "iPhone Microphone")
#: The captured save, with the rate family every config write pins.
SWAPPED = saved(AFTER_XML, auto_family="1")


def with_device(device: Device, xml: bytes) -> bytes:
    """``xml`` with its ``coreaudio`` device set."""
    return saved(xml, device=device[0], dev_name=device[1])


def on(backend: str, xml: bytes) -> bytes:
    """``xml`` with its output backend set."""
    return xml.replace(b'<output type="coreaudio"/>', f'<output type="{backend}"/>'.encode())


def swap(wanted: str, in_use: str) -> dict[str, str]:
    """One replaced ``coreaudio`` device as a report names it."""
    return {"field": "coreaudio_device", "wanted": wanted, "in_use": in_use}


#: The two devices of the captured save as a report names them, the trailing space of ``Shanling M8 `` gone.
SHANLING = swap("Shanling M8", IPHONE[1])


def replaced_in(result: RestoreResult | EngineApplyResult) -> object:
    """The devices a report says HQPlayer replaced, as they go over the wire; None from one that says nothing."""
    return dataclasses.asdict(result).get("replaced")
