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
from hqptuner.lanes.http.readback import Submitted, verified_keys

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
    """One apply's writes of ``merged`` through the form, every pass holding to the same output device.

    A whole-form post rewrites the output device whether or not it was staged. The device held is the one the file named
    before the first post, or the staged one: read afresh on a retry it would be the daemon's replacement.
    """

    def __init__(self, merged: dict[str, str]) -> None:
        """Take the fields every pass writes over the running config."""
        self._merged = merged
        self._held: dict[str, str] | None = None

    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the running config with the merged fields applied as the whole form; return what it should produce."""
        intended = macform.edited_fields(_running_config(backup), self._merged)
        if self._held is None:
            self._held = macform.output_devices(intended)
        intended.update(self._held)
        page = await mgr.require_http().config_page()
        await settle.submit_config(mgr, macform.body(page, intended), mark=mark)
        keys = verified_keys(self._merged, intended) | self._held.keys()
        return Submitted(intended, keys, macform.read_fields, partial(macform.same, page))
