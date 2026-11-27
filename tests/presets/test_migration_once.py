"""The import of the daemon's own presets runs once per process, not once per connect.

On first connect the daemon's ``data/cfgs/*.xml`` are imported into the preset store, from the settings archive that
connect already read. A later import, after the control lane was severed and came back, finds the daemon holding a
profile it gained in between (saved from hqplayerd's own web UI) and leaves it out of the store.

The two halves are pinned apart: the connect on a manager that runs against both fakes, the once-per-process guard on
the import itself, which the connect hands every archive it reads to.
"""

from typing import Any

from conftest import ManagerFactory, StartManager
from fake_config_xml import cfg_xml

from hqptuner.presets import presetlane

#: The profile every fake 8088 archive carries under data/cfgs, there at the first connect.
FIRST_CONNECT_PROFILE = "Test"

#: A profile the daemon gains only after the first connect, as a save from its own web UI would add it.
LATER_PROFILE = "Native"


async def test_a_connect_imports_the_profiles_the_daemon_holds(
    start_manager: StartManager, http_daemon: dict[str, Any]
) -> None:
    manager = await start_manager(http_daemon["_port"])
    assert manager.presetops.store.names() == [FIRST_CONNECT_PROFILE]


async def test_a_second_import_takes_none_of_the_profiles_the_daemon_gained_after_the_first(
    http_manager_factory: ManagerFactory, http_daemon: dict[str, Any]
) -> None:
    manager = http_manager_factory(http_daemon)
    await presetlane.migrate_once(manager, None)
    http_daemon["_saved"][LATER_PROFILE] = cfg_xml(http_daemon)
    await presetlane.migrate_once(manager, None)
    assert manager.presetops.store.names() == [FIRST_CONNECT_PROFILE]
