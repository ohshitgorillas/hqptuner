"""A whole config XML made the running one on a Mac daemon, through its forms: what ``POST /restore`` does elsewhere.

The forms are the ones a staged apply sends (``macconfig``), filled from the config that is sent and not from the one
that is running. Nothing here knows where that config came from.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, override

from hqptuner.conf import httpauth
from hqptuner.conf.mac import macform
from hqptuner.lanes.http import restore
from hqptuner.lanes.http.macconfig import MacForm

if TYPE_CHECKING:  # avoid a circular import at runtime
    from collections.abc import Callable

    from hqptuner.conf.httpforms import ConfigForm
    from hqptuner.core.manager import ConnectionManager
    from hqptuner.lanes import settle
    from hqptuner.lanes.http.readback import Submitted


def _boxes(form: ConfigForm) -> set[str]:
    return {control["name"] or "" for control in form["fields"] if control["type"] == macform.CHECKBOX}


class LoadForm(MacForm):
    """The ``/config`` half of a whole config.

    It answers for every field the config holds, but for those nothing plays through (``macform.idle_fields``).
    """

    def __init__(self, xml: bytes, posting: Callable[[], None]) -> None:
        """Take the config to send, and what to call right before each post."""
        super().__init__({}, {}, posting)
        self._xml = xml

    @override
    async def submit(self, mgr: ConnectionManager, backup: bytes, *, mark: settle.Mark | None) -> Submitted:
        """Post the config as the whole form, a box it says nothing about switched off."""
        if not self._edits:
            form = await mgr.require_http().get_config()
            self._edits = self._merged = macform.whole_config(self._xml, _boxes(form))
        sent = await super().submit(mgr, backup, mark=mark)
        return replace(sent, keys=sent.keys - macform.idle_fields(sent.intended))


async def send_config(mgr: ConnectionManager, xml: bytes, *, posting: Callable[[], None]) -> restore.RestoreResult:
    """Make ``xml`` the running config of a Mac daemon, then verify and self-correct as ``restore.apply`` does.

    Nothing is taken over from the running config but what ``xml`` leaves unsaid, and nothing is pinned: the config is
    sent as it was saved. ``posting`` is called right before each ``/config`` post. The caller has written the safety
    copy. Raises as ``restore.apply`` does.
    """
    declined = httpauth.decline_error(mgr)
    if declined is not None:
        raise declined
    lane = restore.Lane(mgr, copied=True, several=True)
    return restore.outcome_of(mgr, await lane.passes(LoadForm(xml, posting)))
