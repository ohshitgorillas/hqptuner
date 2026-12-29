"""``sdm_nocleanup``, the ``<engine>`` attribute HQPlayer 6.3 has and 6.2 has not (readme §1.2).

The daemon says which of the two it is by its ``/config`` page: a 6.3 page has the box, and the file carries the
attribute only once it is set.
"""

import io
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import fake_http
import pytest
from fake_config_xml import elem_attr
from fake_mac_http import BEFORE_XML, CONFIG_PAGE
from fastapi.testclient import TestClient

from hqptuner.conf.mac import macform
from hqptuner.presets.store.presets import PresetStore

ON_6_3 = {"_nocleanup_box": True, "sdm_nocleanup": "1"}
UNSET_ON_6_3 = {"_nocleanup_box": True}
ON_6_2: dict[str, object] = {}


@pytest.fixture
def http_daemon(request: pytest.FixtureRequest) -> Iterator[dict[str, Any]]:
    """The 8088 fake with the state a case names, in place of the shared one."""
    yield from fake_http.spawn(fake_http.state(**request.param), in_process=True)


def _apply(client: TestClient, **fields: str) -> dict[str, Any]:
    client.post("/api/config/stage", json={"http": fields})
    answer: dict[str, Any] = client.post("/api/config/apply").json()
    return answer


def _nocleanup(xml: bytes) -> str | None:
    return elem_attr(xml, "engine", "sdm_nocleanup")


def _uploaded(daemon: dict[str, Any], member: str = "hqplayerd.xml") -> bytes:
    with zipfile.ZipFile(io.BytesIO(daemon["_restore_bytes"])) as archive:
        return archive.read(member)


@pytest.mark.parametrize(
    ("http_daemon", "value"),
    [(ON_6_3, "1"), ({"_nocleanup_box": True, "sdm_nocleanup": "0"}, "0")],
    indirect=["http_daemon"],
    ids=["on", "off"],
)
def test_the_setting_reads_as_the_config_file_has_it(http_client: TestClient, value: str) -> None:
    assert http_client.get("/api/config").json()["data"]["file"].get("sdm_nocleanup") == value


@pytest.mark.parametrize(
    ("http_daemon", "staged"),
    [(ON_6_3, "0"), (UNSET_ON_6_3, "1")],
    indirect=["http_daemon"],
    ids=["switched off", "switched on where the file had none"],
)
def test_an_applied_change_lands_in_the_daemons_config(
    http_client: TestClient, http_daemon: dict[str, Any], staged: str
) -> None:
    _apply(http_client, sdm_nocleanup=staged)
    assert http_daemon["sdm_nocleanup"] == staged


@pytest.mark.parametrize(
    ("http_daemon", "value"), [(ON_6_3, "1"), (ON_6_2, None)], indirect=["http_daemon"], ids=["6.3", "6.2"]
)
def test_applying_another_setting_uploads_the_attribute_only_where_the_daemon_has_it(
    http_client: TestClient, http_daemon: dict[str, Any], value: str | None
) -> None:
    _apply(http_client, title="Renamed")
    assert _nocleanup(_uploaded(http_daemon)) == value


@pytest.mark.parametrize(
    ("http_daemon", "value"), [(ON_6_3, "1"), (ON_6_2, None)], indirect=["http_daemon"], ids=["6.3", "6.2"]
)
@pytest.mark.usefixtures("http_daemon")
def test_a_saved_preset_holds_the_attribute_only_where_the_daemon_has_it(
    http_client: TestClient, tmp_path: Path, value: str | None
) -> None:
    http_client.post("/api/profile/save", json={"name": "Kept"})
    assert _nocleanup(PresetStore(tmp_path / "presets").read("Kept")) == value


@pytest.mark.parametrize(
    ("xml", "sent"),
    [
        (BEFORE_XML.replace(b' sdm_nocleanup="0"', b' sdm_nocleanup="1"'), "1"),
        (BEFORE_XML.replace(b' sdm_nocleanup="0"', b""), None),
    ],
    ids=["on", "left out"],
)
def test_a_mac_form_leaves_the_box_off_for_a_config_without_the_attribute(xml: bytes, sent: str | None) -> None:
    page = macform.page_controls(
        CONFIG_PAGE.replace('name="sdm_nocleanup" value="1"', 'name="sdm_nocleanup" value="1" checked')
    )
    assert macform.body(page, macform.whole_config(xml, page)).get("sdm_nocleanup") == sent


# --- an edit staged on 6.3, applied once the daemon is a 6.2 one ----------------
# The fake becomes a 6.2 daemon in place and the app is not told, so the last page
# it read is a 6.3 one until something reads it again.

#: The daemon the apply runs on, and the attribute its upload carries.
APPLIED_ON = [("6.3", "0"), ("6.2", None)]


def _staged_then(client: TestClient, daemon: dict[str, Any], release: str, **fields: str) -> None:
    client.post("/api/config/stage", json={"http": fields})
    if release == "6.2":
        daemon.update(_nocleanup_box=False, sdm_nocleanup=None)


@pytest.mark.parametrize("http_daemon", [ON_6_3], indirect=True, ids=[""])
@pytest.mark.parametrize("reread", [False, True], ids=["last page a 6.3 one", "page read since"])
@pytest.mark.parametrize(("release", "value"), APPLIED_ON)
def test_a_batch_with_a_leftover_edit_lands_the_rest_and_the_edit_only_where_the_daemon_has_it(
    http_client: TestClient, http_daemon: dict[str, Any], release: str, value: str | None, *, reread: bool
) -> None:
    _staged_then(http_client, http_daemon, release, sdm_nocleanup="0", title="Renamed")
    if reread:
        http_client.post("/api/config/refresh")
    http_client.post("/api/config/apply")
    sent = _uploaded(http_daemon)
    assert (elem_attr(sent, "title", "value"), _nocleanup(sent)) == ("Renamed", value)


@pytest.mark.parametrize("http_daemon", [ON_6_3], indirect=True, ids=[""])
@pytest.mark.parametrize(("release", "restores"), [("6.3", 1), ("6.2", 0)])
def test_a_leftover_edit_alone_restarts_only_a_daemon_that_has_the_setting(
    http_client: TestClient, http_daemon: dict[str, Any], release: str, restores: int
) -> None:
    _staged_then(http_client, http_daemon, release, sdm_nocleanup="0")
    http_client.post("/api/config/apply")
    assert http_daemon["_restore_attempts"] == restores


@pytest.mark.parametrize("http_daemon", [ON_6_3], indirect=True, ids=[""])
@pytest.mark.parametrize(
    ("refused", "left"),
    [([], {}), (["/config"], {"sdm_nocleanup": "0"})],
    ids=["its page answers", "its page does not answer"],
)
def test_an_apply_on_6_2_clears_a_leftover_edit_once_the_page_says_it_is_one(
    http_client: TestClient, http_daemon: dict[str, Any], refused: list[str], left: dict[str, str]
) -> None:
    _staged_then(http_client, http_daemon, "6.2", sdm_nocleanup="0")
    http_daemon["_fail_paths"] = refused
    http_client.post("/api/config/apply")
    assert http_client.get("/api/config/pending").json()["http"] == left
