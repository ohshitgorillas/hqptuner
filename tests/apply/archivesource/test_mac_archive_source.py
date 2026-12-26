"""Where the settings archive comes from: a daemon reporting platform Mac serves no
``/backup/settings.zip``, so HQPTuner builds the archive from hqplayerd's own config
directory on its machine; every other platform keeps reading the archive over 8088.

The directory reaches each test through ``Config`` (docs/testing.md rule 16), and the
8088 fake counts every ``/backup/settings.zip`` arrival in ``_backup_reads``.
"""

import io
import logging
import os
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import DaemonFactory, StartManager
from narrow import FixtureError

from hqptuner.core.manager import ConnectionManager
from hqptuner.lanes import archivesource
from hqptuner.presets import fileconfig

LOCAL_TITLE = "Read from the local file"
LOCAL_PRESET = "Lounge"
WORKING_XML = f'<?xml version="1.0"?>\n<hqplayerd><title value="{LOCAL_TITLE}"/></hqplayerd>'.encode()
PRESET_XML = b'<?xml version="1.0"?>\n<hqplayerd><title value="Lounge preset"/></hqplayerd>'


@pytest.fixture
def config_dir(tmp_path: Path) -> Path:
    """An hqplayerd per-user config directory: the working config and one preset snapshot."""
    root = tmp_path / "hqplayer"
    (root / "cfgs").mkdir(parents=True)
    (root / "hqplayerd.xml").write_bytes(WORKING_XML)
    (root / "cfgs" / f"{LOCAL_PRESET}.xml").write_bytes(PRESET_XML)
    return root


async def _connected(
    start_manager: StartManager,
    http_daemon: dict[str, Any],
    daemon: DaemonFactory,
    config_dir: Path,
    platform: str,
) -> ConnectionManager:
    """A manager whose first connect has run against a control daemon reporting ``platform``."""
    port, _, _ = await daemon(_platform=platform)
    return await start_manager(http_daemon["_port"], hqp_control_port=port, hqp_config_dir=config_dir)


def _file_title(manager: ConnectionManager) -> str | None:
    file_config = manager.readings.file_config
    return None if file_config is None else file_config["title"]


def _members(archive: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        return sorted(z.namelist())


def _member(archive: bytes, name: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        return z.read(name)


# --- through a running manager ---------------------------------------------------


async def test_mac_connect_imports_the_local_cfgs_preset(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, config_dir: Path
) -> None:
    manager = await _connected(start_manager, http_daemon, daemon, config_dir, "Mac")
    assert manager.presetops.store.exists(LOCAL_PRESET)


async def test_mac_connect_grounds_file_config_from_the_local_hqplayerd_xml_without_requesting_the_archive(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, config_dir: Path
) -> None:
    manager = await _connected(start_manager, http_daemon, daemon, config_dir, "Mac")
    assert (_file_title(manager), http_daemon["_backup_reads"]) == (LOCAL_TITLE, 0)


async def test_non_mac_connect_grounds_file_config_from_the_served_archive(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, config_dir: Path
) -> None:
    http_daemon["title"] = "Served over 8088"
    manager = await _connected(start_manager, http_daemon, daemon, config_dir, "Linux")
    assert _file_title(manager) == "Served over 8088"


async def test_non_mac_file_config_read_requests_the_backup_archive_once(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, config_dir: Path
) -> None:
    manager = await _connected(start_manager, http_daemon, daemon, config_dir, "Linux")
    before = http_daemon["_backup_reads"]
    await fileconfig.load_file_config(manager)
    assert http_daemon["_backup_reads"] - before == 1


# --- the decision ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("info", "mac"),
    [
        ({"platform": "Mac"}, True),
        ({"platform": "Linux"}, False),
        ({"platform": "Windows"}, False),
        ({}, False),
        (None, False),
    ],
    ids=["mac", "linux", "windows", "no platform", "no handshake"],
)
def test_mac_is_named_only_by_a_handshake_reporting_platform_mac(info: dict[str, str] | None, *, mac: bool) -> None:
    assert archivesource.is_mac(info) is mac


# --- the builder -------------------------------------------------------------------


def test_mac_archive_carries_the_working_config_and_snapshots_in_the_backup_shape(config_dir: Path) -> None:
    assert _members(archivesource.build_archive(config_dir)) == ["data/cfgs/Lounge.xml", "hqplayerd.xml"]


@pytest.mark.parametrize(
    ("member", "content"),
    [("hqplayerd.xml", WORKING_XML), ("data/cfgs/Lounge.xml", PRESET_XML)],
    ids=["working config", "snapshot"],
)
def test_mac_archive_carries_each_file_byte_for_byte(config_dir: Path, member: str, content: bytes) -> None:
    assert _member(archivesource.build_archive(config_dir), member) == content


def test_mac_archive_leaves_out_every_other_file_in_the_directory(config_dir: Path) -> None:
    # the daemon's auth and license-key files sit beside its config; the archive is copied into backups
    (config_dir / "hqplayerd.auth").write_bytes(b"secret")
    (config_dir / "hqplayerd.key").write_bytes(b"secret")
    (config_dir / "library.xml").write_bytes(b"<library/>")
    (config_dir / "cfgs" / "notes.txt").write_bytes(b"not a snapshot")
    assert _members(archivesource.build_archive(config_dir)) == ["data/cfgs/Lounge.xml", "hqplayerd.xml"]


# --- a directory missing or unreadable -------------------------------------------


async def test_mac_connect_with_the_config_dir_missing_still_connects(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, tmp_path: Path
) -> None:
    manager = await _connected(start_manager, http_daemon, daemon, tmp_path / "missing", "Mac")
    assert manager.connected.is_set()


async def test_mac_connect_with_the_config_dir_missing_reads_as_the_daemons_empty_archive(
    start_manager: StartManager, http_daemon: dict[str, Any], daemon: DaemonFactory, tmp_path: Path
) -> None:
    http_daemon["_empty"] = True  # the archive a daemon serves with no working config
    served_empty = await _connected(start_manager, http_daemon, daemon, tmp_path / "missing", "Linux")
    mac = await _connected(start_manager, http_daemon, daemon, tmp_path / "missing", "Mac")
    assert mac.readings.file_config == served_empty.readings.file_config


@pytest.fixture
def unreadable_working_config(config_dir: Path) -> Iterator[Path]:
    """The config directory with an ``hqplayerd.xml`` nobody may read."""
    working = config_dir / "hqplayerd.xml"
    working.chmod(0)
    try:
        if os.access(working, os.R_OK):
            raise FixtureError(reason="this process reads a file whose read bits are clear")
        yield working
    finally:
        working.chmod(0o600)


def test_mac_archive_leaves_out_an_unreadable_hqplayerd_xml(unreadable_working_config: Path) -> None:
    assert _members(archivesource.build_archive(unreadable_working_config.parent)) == ["data/cfgs/Lounge.xml"]


def test_mac_archive_warns_naming_an_unreadable_hqplayerd_xml(
    unreadable_working_config: Path, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        archivesource.build_archive(unreadable_working_config.parent)
    assert str(unreadable_working_config) in caplog.text


def test_mac_archive_skips_a_cfgs_entry_that_is_not_a_regular_file(config_dir: Path) -> None:
    (config_dir / "cfgs" / "folder.xml").mkdir()
    assert _members(archivesource.build_archive(config_dir)) == ["data/cfgs/Lounge.xml", "hqplayerd.xml"]
