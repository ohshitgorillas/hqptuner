"""What the page is told of a restore on a Mac daemon, under the key a preset load's answer uses.

The captured page lists no 114, the device of the captured config, so a daemon that keeps running replaces it.
"""

from pathlib import Path

import pytest
from fake_mac_http import BEFORE_XML
from fastapi.testclient import TestClient
from mac_devices import IPHONE, SHANLING, with_device
from mac_preset_rig import mac_api
from mac_rig import WIDE_FFT
from mac_upload import upload


@pytest.mark.parametrize(
    ("written", "key", "value"),
    [
        (WIDE_FFT, "applied", True),
        (BEFORE_XML, "reason", "unconverged"),
        (BEFORE_XML, "diff", {"fft_size": {"want": "4096", "got": "512"}}),
        (WIDE_FFT.replace(b' fft_size="4096"', b""), "diff", {"fft_size": {"want": "4096", "got": None}}),
        (with_device(IPHONE, WIDE_FFT), "replaced", [SHANLING]),
    ],
    ids=["landed", "not landed", "the setting left behind", "a setting gone", "another device"],
)
def test_mac_restore_answers_what_the_forms_left(tmp_path: Path, written: bytes, key: str, value: object) -> None:
    with mac_api(tmp_path, written) as api:
        report = upload(api, WIDE_FFT).json().get("persistent", {})
    assert report.get(key) == value


def test_a_restore_elsewhere_answers_the_size_alone(http_client: TestClient) -> None:
    data = http_client.get("/api/backup").content
    answer = http_client.post("/api/restore", files={"cfgfile": ("settings.zip", data)})
    assert answer.json() == {"bytes": len(data)}
