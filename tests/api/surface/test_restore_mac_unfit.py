"""An upload that holds no whole HQPlayer config is refused on a Mac daemon before anything is stored or sent.

The form would otherwise be posted with every box off, which is what a file it cannot read says.
"""

import json
from pathlib import Path

import pytest
from mac_preset_rig import mac_api
from mac_upload import BACKUP, archive, upload

from hqptuner.conf.presetzip import embed_descriptions

_NO_CONFIG = archive()
#: The archive with one byte of its stored config changed, so its checksum no longer fits.
_CORRUPTED = archive(hqplayerd=BACKUP).replace(b'fft_size="4096"', b'fft_size="4097"')
_CUT_OFF = BACKUP[: BACKUP.index(b"</engine>")]
_OTHER_ENCODING = (
    BACKUP.decode().replace('encoding="utf-8"', 'encoding="iso-8859-1"').replace("HQPlayerEmbedded", "Büro")
).encode("latin-1")


@pytest.mark.parametrize(
    "data",
    [
        _NO_CONFIG,
        _CORRUPTED,
        archive(hqplayerd=b""),
        archive(hqplayerd=_CUT_OFF),
        b"volume = 3",
        b"<settings><engine/></settings>",
        _CUT_OFF,
        _OTHER_ENCODING,
        BACKUP.replace(b'encoding="utf-8"', b'encoding="no-such"'),
    ],
    ids=[
        "an archive without a config",
        "an archive with a corrupted config",
        "an archive with an empty config",
        "an archive with a config cut off",
        "no XML",
        "another root",
        "a config cut off",
        "a config that is not UTF-8",
        "a config in an unknown encoding",
    ],
)
def test_mac_restore_refuses_an_upload_without_a_whole_config_and_posts_nothing(tmp_path: Path, data: bytes) -> None:
    with mac_api(tmp_path) as api:
        refused = upload(api, data)
        assert (refused.json().get("code"), api.paths()) == ("invalid_input", [])


def test_mac_restore_that_is_refused_merges_none_of_the_descriptions_it_carries(tmp_path: Path) -> None:
    entry = {"text": "warm", "updated": "2000-01-01T00:00:00+00:00"}
    carried = json.dumps({"schema": 1, "profiles": {"Den": entry}}).encode()
    unfit, fit = (embed_descriptions(archive(hqplayerd=xml), carried) for xml in (_CUT_OFF, BACKUP))
    store = tmp_path / "descriptions.json"
    with mac_api(tmp_path) as api:
        upload(api, unfit)
        after_refusal = store.exists()
        upload(api, fit)
    assert (after_refusal, store.exists()) == (False, True)
