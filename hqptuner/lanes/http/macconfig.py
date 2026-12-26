"""The write half of a persistent apply on a Mac daemon: one whole ``POST /config`` a pass.

A Mac daemon serves no ``POST /restore``. Its ``/config`` form is submitted whole, filled from the daemon's own
``hqplayerd.xml`` and never from the page, whose device lists leave out a device that is not connected. The daemon
writes the file, and reading it back is what proves the post: a refusal answers 200 as well.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from hqptuner.conf import engineconf, presetzip
from hqptuner.conf.mac import macform
from hqptuner.lanes import settle
from hqptuner.lanes.http.readback import Submitted, readback_keys, verified_keys

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.core.manager import ConnectionManager


def _running_config(backup: bytes) -> bytes:
    """Return the archive's working config; ``NoWorkingConfigError`` when it is missing or empty.

    An empty file would leave every field to the page's own value, which would replace the user's.
    """
    xml = presetzip.snapshot_member(backup, None)
    if not xml.strip():
        raise presetzip.NoWorkingConfigError(archive=engineconf.archive_summary(backup))
    return xml


class MacForm:
    """One apply's writes through the form, every pass holding to what the file named before the first post.

    A whole-form post rewrites the output device whether or not it was staged, and a fixed volume at -6 dB, which the
    page's one box cannot say. The apply answers for both. Read afresh on a retry they would be the daemon's
    replacement.
    """

    def __init__(self, edits: dict[str, str], merged: dict[str, str]) -> None:
        """Take the staged edits, and the fields every pass writes over the running config, the edits among them."""
        self._edits = edits
        self._merged = merged
        self._held: dict[str, str] | None = None

    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the running config with the merged fields applied as the whole form; return what it should produce.

        Nothing is posted when the form can say none of the staged edits: the restart would buy nothing.
        """
        xml = _running_config(backup)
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
        intended.update(self._held)
        kept = {name: running.get(name, "") for name in absent & {macform.VOLUME_FIXED}}
        await settle.submit_config(mgr, macform.body(page, {**intended, **kept}), mark=mark)
        keys = verified_keys(self._merged, intended) | unsent | self._held.keys()
        once = macform.said_once(running, intended)
        return Submitted(intended, keys, macform.read_fields, same, unsent, once)

    def _to_hold(self, running: dict[str, str], intended: dict[str, str]) -> dict[str, str]:
        """Return the fields the apply answers for beside its own: the output device, and an unstaged -6 dB level."""
        held = macform.output_devices(intended)
        if macform.VOLUME_FIXED not in self._edits and running.get(macform.VOLUME_FIXED) == macform.VOLUME_FIXED_LOW:
            held[macform.VOLUME_FIXED] = macform.VOLUME_FIXED_LOW
        return held
