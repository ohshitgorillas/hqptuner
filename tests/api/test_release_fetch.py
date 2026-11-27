"""The release reading retains the version answered by the daemon's about page.

The about page is read ungated, at the configured 8088 port, by the connect body on the control connection, so a case
runs managers with no management credentials: the config forms are not part of what it reads."""

from typing import Any

import fake_http
import pytest
from apps import settled
from conftest import DaemonFactory
from fixtures_daemons import ManagerRig
from narrow import FixtureError
from virtual_clock import VirtualClock

from hqptuner.core.manager import ConnectionManager

#: The release the stock 8088 daemon's about page answers with.
ANSWERED_RELEASE = "6.0.2"

#: 8088 daemon state overrides under which the release is never read: the about page refused, and an about page
#: that answers with no Version heading.
UNREAD_RELEASES = [
    pytest.param({"_fail_paths": ["/about"]}, id="about_page_refused"),
    pytest.param({"_about_body": "<html><body><h1>About</h1></body></html>"}, id="about_page_carries_no_version"),
]


async def _manager_on(
    daemon: DaemonFactory, manager_rig: ManagerRig, **overrides: object
) -> tuple[ConnectionManager, dict[str, Any]]:
    """A manager with no credentials on a control fake of its own, reading the about page of an 8088 fake whose state
    carries ``overrides``, and that fake's state."""
    port, _log, _state = await daemon()
    about = manager_rig.serve(fake_http.state(**overrides))
    return manager_rig.start(port, None, hqp_http_port=int(about["_port"])), about


@pytest.mark.parametrize("overrides", UNREAD_RELEASES)
async def test_a_release_that_was_not_read_remains_absent_in_readings(
    daemon: DaemonFactory, manager_rig: ManagerRig, clock: VirtualClock, overrides: dict[str, object]
) -> None:
    unread, unread_about = await _manager_on(daemon, manager_rig, **overrides)
    answering, answering_about = await _manager_on(daemon, manager_rig)
    await settled(clock)
    # the lookup is the only request a manager with no credentials makes of the 8088 fake, so a fake that was never
    # asked means the connect body has not run and the readings below would be absent for that reason
    if min(unread_about["_requests"], answering_about["_requests"]) == 0:
        raise FixtureError(reason="a manager never asked for the about page")
    releases = (unread.readings.release, answering.readings.release)
    assert releases == (None, ANSWERED_RELEASE)
