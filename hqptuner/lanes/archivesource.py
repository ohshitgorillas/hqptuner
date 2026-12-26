"""Where a settings archive comes from: ``/backup/settings.zip``, or hqplayerd's config directory on a Mac.

A daemon whose GetInfo reports platform ``Mac`` serves no ``/backup/settings.zip``. Its
``hqplayerd.xml`` and ``cfgs/`` sit in the per-user config directory on the machine it runs
on, which is HQPTuner's own machine, so the archive is built from there in the shape
``/backup`` serves: ``hqplayerd.xml`` at the root and each snapshot as ``data/cfgs/<name>.xml``.
Every reader of the archive parses that shape and none of them knows which source it came from.

Only those two kinds of file enter the built archive. The daemon's auth and license-key files
sit beside them, and a copy of every archive is written into HQPTuner's backup directory.

Building never raises. A missing directory or file is left out, and so is one that cannot be
read, with a warning; the readers take the result as they take the daemon's empty archive.
"""

from __future__ import annotations

import io
import logging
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

log = logging.getLogger(__name__)


def is_mac(info: dict[str, str] | None) -> bool:
    """Whether a GetInfo reading names a Mac daemon; no reading names none."""
    return info is not None and info.get("platform") == MAC_PLATFORM


def build_archive(config_dir: Path) -> bytes:
    """Return an archive in ``/backup``'s shape holding ``config_dir``'s working config and preset snapshots."""
    members = {WORKING_CONFIG: config_dir / WORKING_CONFIG}
    snapshot_dir = config_dir / SNAPSHOT_DIR
    if snapshot_dir.is_dir():
        members |= {SNAPSHOT_PREFIX + p.name: p for p in sorted(snapshot_dir.glob("*.xml"))}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in members.items():
            if path.is_file():
                _add(z, name, path)
    return out.getvalue()


def _add(z: zipfile.ZipFile, name: str, path: Path) -> None:
    """Write ``path`` into ``z`` as ``name``; a file that cannot be read is left out, with a warning."""
    try:
        z.writestr(name, path.read_bytes())
    except OSError as exc:
        log.warning("hqplayerd config file %s left out of the settings archive: %s", path, exc)


async def settings_archive(mgr: ConnectionManager) -> bytes:
    """Return the daemon's settings archive: built from the local config directory on a Mac, else ``/backup``."""
    if is_mac(mgr.readings.info):
        return build_archive(mgr.cfg.hqp_config_dir)
    return await mgr.require_http().backup()
