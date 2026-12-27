"""The write half of a persistent apply on a Mac daemon: one whole ``POST /config`` a pass.

A Mac daemon serves no ``POST /restore``. Its ``/config`` form is submitted whole, filled from the daemon's own
``hqplayerd.xml`` and never from the page, whose device lists leave out a device that is not connected. The daemon
writes the file, and reading it back is what proves the post: a refusal answers 200 as well.
"""

from __future__ import annotations

import logging
from functools import partial
from typing import TYPE_CHECKING, override

from hqptuner.conf import engineconf, presetzip
from hqptuner.conf.mac import macform, outputdevice
from hqptuner.lanes import settle
from hqptuner.lanes.http import devices
from hqptuner.lanes.http.readback import PassVerdict, ReplacedDevice, Submitted, WriteForm, readback_keys, verified_keys

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Callable, Collection

    from hqptuner.conf.httpforms import ConfigForm
    from hqptuner.core.manager import ConnectionManager

log = logging.getLogger(__name__)


def running_config(backup: bytes) -> bytes:
    """Return the archive's working config; ``NoWorkingConfigError`` when it is missing or empty.

    An empty file would leave every field to the page's own value, which would replace the user's.
    """
    xml = presetzip.snapshot_member(backup, None)
    if not xml.strip():
        raise presetzip.NoWorkingConfigError(archive=engineconf.archive_summary(backup))
    return xml


def device_name(form: ConfigForm | None, field: str, value: str, identity: outputdevice.Identity) -> str:
    """Return what a device is called: its name in the config file, else its label on the page, else its value."""
    return outputdevice.name_of(identity) or (devices.labels(form, field) or {}).get(value) or value


def _wanted_devices(
    form: ConfigForm | None, xml: bytes, running: dict[str, str], intended: dict[str, str]
) -> dict[str, devices.WantedDevice]:
    """Return the output devices ``intended`` plays through, each with the identity and name known before the post.

    ``form`` is the page as last polled, the only place a device picked and gone since still has its label.
    """
    wanted: dict[str, devices.WantedDevice] = {}
    for field, value in macform.output_devices(intended).items():
        label = (devices.labels(form, field) or {}).get(value, "")
        configured = value == running.get(field)
        identity = (
            outputdevice.read_identity(xml, field) if configured else outputdevice.picked_identity(field, value, label)
        )
        wanted[field] = devices.WantedDevice(identity, device_name(form, field, value, identity))
    return wanted


async def unsaved_live(mgr: ConnectionManager, xml: bytes, live: dict[str, str]) -> dict[str, str]:
    """Return the settings changed live that the ``/config`` page carries and the running config ``xml`` lacks."""
    page = await mgr.require_http().config_page()
    running = macform.read_fields(xml)
    return {
        name: value
        for name, value in live.items()
        if name in page and not macform.same(page, name, value, running.get(name))
    }


class MacForm(WriteForm):
    """One apply's writes through the form, every pass holding to what the file named before the first post.

    A whole-form post rewrites the output device whether or not it was staged, and a fixed volume at -6 dB, which the
    page's one box cannot say. The apply answers for both. Read afresh on a retry they would be the daemon's
    replacement.

    The daemon does not accept a device its page does not list, and puts another in its place. That device cannot land,
    so the apply takes the one HQPlayer chose and names both.
    """

    def __init__(
        self, edits: dict[str, str], merged: dict[str, str], posting: Callable[[], None] = lambda: None
    ) -> None:
        """Take the staged edits, and the fields every pass writes over the running config, the edits among them.

        ``posting`` is called right before each post.
        """
        self._posting = posting
        self._edits = edits
        self._merged = merged
        self._held: dict[str, str] | None = None
        self._devices: dict[str, devices.WantedDevice] = {}
        #: The wanted devices no option of the page has the name of, so whatever plays is another one.
        self._unlisted: set[str] = set()
        self._configured: dict[str, outputdevice.Identity] = {}
        self._preferred: dict[str, outputdevice.Identity] = {}

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the running config with the merged fields applied as the whole form; return what it should produce.

        Nothing is posted when the form can say none of the staged edits: the restart would buy nothing.
        """
        xml = running_config(backup)
        running = macform.read_fields(xml)
        intended = macform.edited_fields(xml, self._merged)
        page = await mgr.require_http().config_page()
        absent = macform.not_carried(page, self._edits)
        same = partial(macform.same, page)
        unsent = frozenset(readback_keys(absent))
        if absent >= self._edits.keys():
            return Submitted(intended, set(unsent), macform.read_fields, same, unsent, posted=False)
        if self._held is None:
            self._held = self._to_hold(running, intended)
            self._devices = self._devices or _wanted_devices(mgr.readings.config_form, xml, running, intended)
            self._configured = {field: outputdevice.read_identity(xml, field) for field in self._devices}
            self._preferred = {
                field: mgr.presetops.devices.preferred(field, identity) for field, identity in self._configured.items()
            }
        intended.update(self._held)
        kept = {name: running.get(name, "") for name in absent & macform.FIXED_LEVELS}
        self._posting()
        await settle.submit_config(mgr, macform.body(page, {**intended, **kept}), mark=mark)
        keys = verified_keys(self._merged, intended) | unsent | self._held.keys()
        once = macform.said_once(running, intended)
        return Submitted(intended, keys, macform.read_fields, same, unsent, once, before=xml)

    def _to_hold(self, running: dict[str, str], intended: dict[str, str]) -> dict[str, str]:
        """Return the fields the apply answers for beside its own: the output device, and an unstaged -6 dB level."""
        held = macform.output_devices(intended)
        if macform.VOLUME_FIXED not in self._edits and running.get(macform.VOLUME_FIXED) == macform.VOLUME_FIXED_LOW:
            held[macform.VOLUME_FIXED] = macform.VOLUME_FIXED_LOW
        return held

    @override
    async def settled(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> bool:
        """Whether a config read back is as far as this pass gets: all of it landed, but for devices that cannot.

        A lost device settles only in a file the daemon has rewritten since the post, and only when the page, re-read,
        does not list it. Until then the file may still say what it said before.
        """
        if self._unlisted and xml == sent.before:
            return False
        diff = sent.diff(sent.read(xml))
        lost = {field: values for field, values in diff.items() if field in self._devices}
        if not diff.keys() <= sent.unsent | lost.keys():
            return False
        if not lost:
            return True
        if xml == sent.before or any(values["got"] is None for values in lost.values()):
            return False
        return devices.unlisted(await settle.reread(mgr, mgr.require_http().get_config()), lost).keys() == lost.keys()

    @override
    async def judge(self, mgr: ConnectionManager, sent: Submitted, xml: bytes) -> PassVerdict:
        """Say how ``xml``, the config last read back, differs from what the pass sent; empty when none was read.

        A device the page does not list, with another in its place, is set apart as replaced, and so is one whose id
        the page now gives to another. One with nothing in its place gave the user nothing to take, and stays a
        divergence.

        Either way the presets are told which device to go on naming (``PreferredDevices``).
        """
        realized = sent.read(xml) if xml else {}
        diff = sent.diff(realized)
        gone = await devices.unfixable(mgr, diff)
        in_use = macform.output_devices(realized)
        others = {field for field in self._unlisted & in_use.keys() if self._is_other(mgr, xml, field, in_use[field])}
        taken = in_use.keys() & self._devices.keys() & (gone.keys() | others)
        replaced = [self._replaced(mgr, xml, field, realized[field]) for field in sorted(taken)]
        rest = {field: values for field, values in diff.items() if field not in taken}
        gone = {field: device for field, device in gone.items() if field not in taken}
        self._record_devices(mgr, xml, diff.keys() | taken, applied=not rest)
        return PassVerdict(rest, gone, repeatable=sent.repeatable(rest), posted=sent.posted, replaced=replaced)

    def _is_other(self, mgr: ConnectionManager, xml: bytes, field: str, value: str) -> bool:
        """Whether the device ``xml`` holds for ``field`` has another name than the wanted one."""
        identity = outputdevice.read_identity(xml, field)
        return device_name(mgr.readings.config_form, field, value, identity) != self._devices[field].name

    def _replaced(self, mgr: ConnectionManager, xml: bytes, field: str, value: str) -> ReplacedDevice:
        """Name the device wanted for ``field`` and the one ``xml`` holds in its place."""
        identity = outputdevice.read_identity(xml, field)
        in_use = device_name(mgr.readings.config_form, field, value, identity)
        device = ReplacedDevice(field, self._devices[field].name, in_use)
        log.warning("HQPlayer replaced the output device it does not list: %s", device)
        return device

    def _record_devices(self, mgr: ConnectionManager, xml: bytes, lost: Collection[str], *, applied: bool) -> None:
        """Record, for each device the apply holds, the one ``xml`` names now and the one a preset should name.

        ``lost`` are the fields whose wanted device is not the one in use.

        A device the user staged is theirs once it landed or the apply did. Otherwise the preset keeps the device
        preferred before the apply, looked up before the first post: a pass overwrites the record, and the next one
        has to come to the same answer.
        """
        for field, wanted in self._devices.items():
            in_use = outputdevice.read_identity(xml, field)
            if not in_use:
                continue
            landed = field not in lost
            if field in self._edits and (landed or applied):
                preferred = in_use if landed else wanted.identity
            else:
                preferred = self._preferred[field] or (in_use if landed else self._configured[field])
            mgr.presetops.devices.record(field, preferred=preferred, in_use=in_use)
