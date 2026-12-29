"""A restore on a Mac daemon never lets the mix of two configs it passes through into a stored preset."""

import asyncio
from pathlib import Path

import pytest
from fake_mac_http import BEFORE_XML
from mac_preset_rig import holding, mac_api
from mac_rig import WIDE_FFT, MatrixSide, StartMac, rewrite_late, saved
from mac_upload import BACKUP, LANDS, archive, upload

from hqptuner.presets import maclane

ATTIC = saved(BEFORE_XML, quick_pause="1")


@pytest.mark.parametrize(
    ("matrix", "active"),
    [(LANDS, "Attic"), (MatrixSide(), None)],
    ids=["landed", "not landed"],
)
def test_mac_restore_keeps_the_active_preset_only_when_it_landed_and_never_changes_its_file(
    tmp_path: Path, matrix: MatrixSide, active: str | None
) -> None:
    with mac_api(tmp_path, WIDE_FFT, matrix=matrix, active="Attic", Attic=ATTIC) as api:
        upload(api, archive(hqplayerd=BACKUP))
        assert (api.store.active, api.store.read("Attic")) == (active, ATTIC)


def test_mac_restore_that_fails_before_any_post_leaves_the_preset_active(tmp_path: Path) -> None:
    with mac_api(tmp_path, active="Attic", Attic=ATTIC) as api:
        api.daemon.config_page = ""
        upload(api, archive(hqplayerd=BACKUP))
        assert (api.paths(), api.store.active) == ([], "Attic")


def test_mac_restore_the_daemon_drops_after_a_post_leaves_no_preset_active(tmp_path: Path) -> None:
    with mac_api(tmp_path, active="Attic", Attic=ATTIC) as api:
        api.daemon.refusals = [401] * 99
        upload(api, archive(hqplayerd=BACKUP))
        assert (api.paths(), api.store.active) == (["/config"], None)


def test_mac_restore_posts_to_no_profile_route(tmp_path: Path) -> None:
    with mac_api(tmp_path, WIDE_FFT, matrix=LANDS, active="Attic", Attic=ATTIC) as api:
        upload(api, archive(hqplayerd=BACKUP))
        assert api.paths() == ["/config", "/matrix"]


async def test_mac_restore_leaves_no_preset_active_while_the_file_does_not_hold_it_yet(start_mac: StartMac) -> None:
    mac = await holding(start_mac(BEFORE_XML), active="Attic", Attic=ATTIC)
    late = asyncio.create_task(rewrite_late(mac, WIDE_FFT))
    await maclane.restore(mac.manager, WIDE_FFT)
    assert (await late, mac.manager.presetops.store.active) == (None, "Attic")


async def test_mac_restore_leaves_no_preset_active_when_the_one_before_it_was_deleted_meanwhile(
    start_mac: StartMac,
) -> None:
    mac = await holding(start_mac(BEFORE_XML), active="Attic", Attic=ATTIC)

    async def delete_and_land() -> None:
        await rewrite_late(mac, WIDE_FFT)
        mac.manager.presetops.store.delete("Attic")

    late = asyncio.create_task(delete_and_land())
    await maclane.restore(mac.manager, WIDE_FFT)
    await late
    assert (mac.daemon.paths(), mac.manager.presetops.store.active) == (["/config"], None)
