"""A preset save on a Mac daemon takes the working config from hqplayerd's config directory.

The directory reaches the manager through ``Config`` (docs/testing.md rule 16); the 8088 fake
counts every ``/backup/settings.zip`` arrival in ``_backup_reads``.
"""

from pathlib import Path
from typing import Any

from conftest import DaemonFactory, StartManager

from hqptuner.conf import presetconf

LOCAL_TITLE = "Saved from the local file"


async def test_mac_save_stores_the_local_working_config_without_requesting_the_archive(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, tmp_path: Path
) -> None:
    config_dir = tmp_path / "hqplayer"
    config_dir.mkdir()
    (config_dir / "hqplayerd.xml").write_text(
        f'<?xml version="1.0"?>\n<hqplayerd><title value="{LOCAL_TITLE}"/></hqplayerd>'
    )
    port, _, _ = await daemon(_platform="Mac")
    manager = await start_manager(http_daemon["_port"], hqp_control_port=port, hqp_config_dir=config_dir)
    await manager.presetops.save_preset("Desk")
    stored = presetconf.read_config(manager.presetops.store.read("Desk"))
    assert (stored["title"], http_daemon["_backup_reads"]) == (LOCAL_TITLE, 0)
