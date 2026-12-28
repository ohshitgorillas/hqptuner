"""The Mac ``/config`` form ships no filter, so an apply through it releases none of the parked uploads."""

from conftest import minimal_wave
from mac_rig import QUICK_PAUSED, StartMac


async def test_mac_parked_filter_is_still_parked_after_an_applied_config_change(start_mac: StartMac) -> None:
    mac = await start_mac(QUICK_PAUSED)
    mac.manager.presetops.park_filter("room.wav", minimal_wave())
    await mac.manager.applyops.apply({}, {"quick_pause": "1"})
    assert list(mac.manager.presetops.parked_filter_members()) == ["data/room.wav"]
