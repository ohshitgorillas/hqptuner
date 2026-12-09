"""The 6.3 ``ringlimit`` attribute of the live ``<matrix>``: read as
``matrix_ringlimit``, and written onto the config the daemon runs."""

from fastapi.testclient import TestClient

from hqptuner.conf import presetconf

WITH_RINGLIMIT = b'<hqplayerd><engine><matrix enabled="1" iir2fir="2" ringlimit="12.375"></matrix></engine></hqplayerd>'
WITHOUT_RINGLIMIT = b'<hqplayerd><engine><matrix enabled="1" iir2fir="2"></matrix></engine></hqplayerd>'


def test_ringlimit_on_the_live_matrix_reads_back_at_its_value() -> None:
    assert presetconf.read_config(WITH_RINGLIMIT).get("matrix_ringlimit") == "12.375"


def test_a_matrix_without_ringlimit_reads_back_without_one() -> None:
    assert "matrix_ringlimit" not in presetconf.read_config(WITHOUT_RINGLIMIT)


def test_an_applied_ringlimit_lands_on_the_running_matrix(http_client: TestClient) -> None:
    http_client.post("/api/config/stage", json={"http": {"matrix_ringlimit": "0.875"}})
    http_client.post("/api/config/apply")
    assert http_client.get("/api/config").json()["data"]["file"].get("matrix_ringlimit") == "0.875"


def test_clearing_ringlimit_removes_it_from_the_live_matrix() -> None:
    assert b"ringlimit" not in presetconf.apply_edits(WITH_RINGLIMIT, {"matrix_ringlimit": ""})


def test_clearing_ringlimit_on_a_matrix_without_one_adds_none() -> None:
    assert b"ringlimit" not in presetconf.apply_edits(WITHOUT_RINGLIMIT, {"matrix_ringlimit": ""})
