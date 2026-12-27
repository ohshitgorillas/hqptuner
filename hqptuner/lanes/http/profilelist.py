"""HQPlayer's own profile list on a Mac daemon, kept up to date through ``/config/profile/save`` and ``/delete``.

A Mac daemon serves no ``/restore``, which is what writes an entry elsewhere. ``profile/save`` stores the config the
daemon is running, and over a name it already lists it does nothing, under the same 200 as a save that worked. So a
listed name is deleted first, and the ``profile`` select of the ``/config`` page says what became of either post.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from hqptuner.lanes import settle

if TYPE_CHECKING:  # avoid a circular import at runtime
    from hqptuner.core.manager import ConnectionManager

_INTERVAL = 1.0


async def replace(mgr: ConnectionManager, name: str) -> bool:
    """Make the running config HQPlayer's entry for ``name``; False when that did not show by the alarm deadline."""
    return bool(await settle.poll_until(mgr, _Entry(mgr, name).step, interval=_INTERVAL))


class _Entry:
    """One entry on its way into the list, a step at a time."""

    def __init__(self, mgr: ConnectionManager, name: str) -> None:
        """Take the name; nothing is read or sent before the first step."""
        self._mgr = mgr
        self._name = name
        #: Whether the page has listed anything yet: from then on a refusal is a restart, not the password.
        self._read = False
        #: Whether the page has shown the name gone, so that one listed now is the entry this put there.
        self._cleared = False
        #: The posts the daemon answered. One it answered is not sent again: the page is what says it took.
        self._answered: set[str] = set()

    async def step(self) -> bool:
        """Read the list and send the post it calls for; True once the list holds the new entry."""
        listed = await self._listed()
        if listed is None:
            return False
        if listed and self._cleared:
            return True
        self._cleared |= not listed
        if listed:
            await self._post("delete", profile=self._name)
        else:
            await self._post("save", profile_name=self._name)
        return False

    async def _listed(self) -> bool | None:
        """Whether the page lists the name; None when it does not answer, or answers with no list on it."""
        page = self._mgr.require_http().get_config()
        form = await (settle.reread(self._mgr, page) if self._read else page)
        if form is None or form["profiles"] is None:
            return None
        self._read = True
        return self._name in {option["value"] for option in form["profiles"]["options"]}

    async def _post(self, action: str, **fields: str) -> None:
        if action not in self._answered and await settle.reread(self._mgr, self._send(action, fields)):
            self._answered.add(action)

    async def _send(self, action: str, fields: dict[str, str]) -> bool:
        await self._mgr.require_http().post_profile(action, **fields)
        return True
