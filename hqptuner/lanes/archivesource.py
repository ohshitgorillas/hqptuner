"""Where a settings archive comes from: ``/backup/settings.zip``, or hqplayerd's config directory on a Mac.

A daemon whose GetInfo reports platform ``Mac`` serves no ``/backup/settings.zip``. Its
``hqplayerd.xml`` and ``cfgs/`` sit in the per-user config directory on the machine it runs
on, which is HQPTuner's own machine, so the archive is built from there in the shape
``/backup`` serves: ``hqplayerd.xml`` at the root and each snapshot as ``data/cfgs/<name>.xml``.
Every reader of the archive parses that shape and none of them knows which source it came from.

Only those two kinds of file enter the built archive. The daemon's auth and license-key files
sit beside them, and a copy of every archive is written into HQPTuner's backup directory.
"""

from __future__ import annotations

import io
import zipfile
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # avoid a circular import at runtime
    from pathlib import Path

    from hqptuner.core.manager import ConnectionManager

#: The platform a Mac daemon's GetInfo reports.
MAC_PLATFORM = "Mac"
WORKING_CONFIG = "hqplayerd.xml"
SNAPSHOT_DIR = "cfgs"
#: Where ``/backup`` carries the daemon's preset snapshots.
SNAPSHOT_PREFIX = "data/cfgs/"


def is_mac(info: dict[str, str] | None) -> bool:
    """Whether a GetInfo reading names a Mac daemon; no reading names none."""
    return info is not None and info.get("platform") == MAC_PLATFORM


def build_archive(config_dir: Path) -> bytes:
    """Return an archive in ``/backup``'s shape holding ``config_dir``'s working config and preset snapshots."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(WORKING_CONFIG, (config_dir / WORKING_CONFIG).read_bytes())
        for snapshot in sorted((config_dir / SNAPSHOT_DIR).glob("*.xml")):
            z.writestr(SNAPSHOT_PREFIX + snapshot.name, snapshot.read_bytes())
    return out.getvalue()


async def settings_archive(mgr: ConnectionManager) -> bytes:
    """Return the daemon's settings archive: built from the local config directory on a Mac, else ``/backup``."""
    if is_mac(mgr.readings.info):
        return build_archive(mgr.cfg.hqp_config_dir)
    return await mgr.require_http().backup()
