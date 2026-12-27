"""What the Mac preset cases share: a rig with presets stored, and what its daemon and its store hold afterwards."""

from collections.abc import Awaitable
from pathlib import Path

from mac_rig import MacRig


async def holding(start: Awaitable[MacRig], *, active: str | None = None, **presets: bytes) -> MacRig:
    """The rig with each of ``presets`` stored, ``active`` the active one, and auto-save on."""
    mac = await start
    store = mac.manager.presetops.store
    for name, xml in presets.items():
        store.save(name, xml)
    store.set_active(active)
    store.set_autosave(enabled=True)
    return mac


def posted(mac: MacRig) -> list[tuple[str, dict[str, str]]]:
    """Every post the daemon was sent, with its fields."""
    return [(post.path, post.fields) for post in mac.daemon.posts]


def safety_copies(state: Path) -> int:
    """How many safety copies stand in the backup directory of the manager started over ``state``."""
    return len(list((state / "backups").glob("*.zip")))
