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


async def submit(
    mgr: ConnectionManager, backup: bytes, merged: dict[str, str], *, mark: settle.Mark | None
) -> Submitted:
    """Post the running config with ``merged`` applied as the whole form, and return what it should produce."""
    intended = macform.edited_fields(_running_config(backup), merged)
    page = await mgr.require_http().config_page()
    await settle.submit_config(mgr, macform.body(page, intended), mark=mark)
    return Submitted(intended, verified_keys(merged, intended), macform.read_fields, partial(macform.same, page))
