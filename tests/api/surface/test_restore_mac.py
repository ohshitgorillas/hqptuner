"""A settings backup uploaded on a Mac daemon, which serves no ``/restore``, goes through its two forms."""

import io
import zipfile
from pathlib import Path

import pytest
from fake_mac_http import BEFORE_XML
from mac_preset_rig import mac_api
from mac_rig import WIDE_FFT
from mac_upload import BACKUP, LANDS, ROWS, archive, upload


@pytest.mark.parametrize(
    "data",
    [archive(hqplayerd=BACKUP), archive(Speakers=BACKUP), BACKUP],
    ids=["an archive", "an archive made with a profile active", "a bare config"],
)
def test_mac_restore_posts_the_backups_settings_and_then_its_matrix(tmp_path: Path, data: bytes) -> None:
    with mac_api(tmp_path, WIDE_FFT, matrix=LANDS) as api:
        upload(api, data)
        sent = [(post.path, post.fields.get("fft_size"), post.fields.get("process_1")) for post in api.daemon.posts]
    assert sent == [("/config", "4096", None), ("/matrix", None, ROWS[1])]


def test_mac_restore_keeps_one_safety_copy_of_the_config_that_was_running(tmp_path: Path) -> None:
    with mac_api(tmp_path, WIDE_FFT, matrix=LANDS) as api:
        upload(api, archive(hqplayerd=BACKUP))
    copies = [zipfile.ZipFile(io.BytesIO(path.read_bytes())) for path in tmp_path.glob("*.zip")]
    assert [copy.read("hqplayerd.xml") for copy in copies] == [BEFORE_XML]


def test_mac_restore_is_refused_when_the_daemon_answers_no_write(tmp_path: Path) -> None:
    with mac_api(tmp_path) as api:
        api.daemon.config_page = ""
        refused = upload(api, archive(hqplayerd=BACKUP))
        assert (refused.json().get("code"), api.paths()) == ("daemon_write_failed", [])


def test_mac_restore_is_refused_when_the_macs_own_config_is_missing(tmp_path: Path) -> None:
    with mac_api(tmp_path) as api:
        api.daemon.config_file.unlink()
        refused = upload(api, archive(hqplayerd=BACKUP))
        assert (refused.json().get("code"), api.paths()) == ("invalid_input", [])
