"""Write-path REST surface: staging validation, the pending buffer, and apply
guards. The manager is pointed at a closed local port, so the connection
endpoints under test never reach a real daemon; the connected apply path is
validated live on Opal. The `http_client` fixture (conftest) wires the
http lane to the faithful fake 8088 daemon for the applies that need one."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from httpx import Response

from hqptuner.api.routes.pending import apply_succeeded
from hqptuner.core.applyops import ApplyReport
from hqptuner.lanes.http.restore import (
    Diff,
    RestoreConverged,
    RestoreDeclined,
    RestoreResult,
    RestoreUnavailable,
    RestoreUnconverged,
    UnfixableDevice,
)
from hqptuner.presets.presetops import PresetAftermath


def test_stage_rejects_unknown_live_setting(api_client: TestClient) -> None:
    resp = api_client.post("/api/config/stage", json={"live": {"bogus": {"value": "1"}}})
    assert resp.status_code == 422


#: The request sent after one live edit is staged, and the live buffer it leaves:
#: a read leaves the stage alone, a discard and a later drop each empty it.
FOLLOW_UPS = [
    pytest.param("GET", "/api/config/pending", None, {"shaper": {"value": "5"}}, id="staged"),
    pytest.param("DELETE", "/api/config/pending", None, {}, id="discarded"),
    pytest.param("POST", "/api/config/stage", {"drop": {"live": {"shaper": ["value"]}}}, {}, id="dropped"),
]


@pytest.mark.parametrize(("method", "path", "body", "expected"), FOLLOW_UPS)
def test_a_discard_or_a_later_drop_empties_the_pending_buffer_a_stage_filled(
    api_client: TestClient, method: str, path: str, body: dict[str, Any] | None, expected: dict[str, Any]
) -> None:
    api_client.post("/api/config/stage", json={"live": {"shaper": {"value": "5"}}})
    api_client.request(method, path, json=body)
    assert api_client.get("/api/config/pending").json()["live"] == expected


def test_failed_apply_preserves_the_staged_edits(api_client: TestClient) -> None:
    # daemon unreachable (closed port) → apply fails; staging must survive so
    # the user does not silently lose the edit
    api_client.post("/api/config/stage", json={"live": {"shaper": {"value": "5"}}})
    api_client.post("/api/config/apply")
    assert api_client.get("/api/config/pending").json()["live"]["shaper"]["value"] == "5"


def test_an_apply_whose_live_readback_fails_preserves_staging(chain_api: Callable[..., TestClient]) -> None:
    # the setter is answered OK and the State readback after it is refused: the live write reports failed
    # without an exception, so the route is the one deciding the staged edit survives
    client = chain_api(_error="State", _error_text="State unavailable")
    client.post("/api/config/stage", json={"live": {"shaper": {"value": "5"}}})
    client.post("/api/config/apply")
    assert client.get("/api/config/pending").json()["live"]["shaper"]["value"] == "5"


#: What the daemon rejecting the value `REJECT` reads back as, and a preset's endpoint that is gone.
REJECTED: Diff = {"title": {"want": "REJECT", "got": "Opal"}}
GONE = UnfixableDevice(want="GHOST/hw:CARD=Gone,DEV=0", available=["S30/hw:CARD=Other,DEV=0"])

#: The persistent lane's answer to an apply, and whether the staged edits took: the daemon answering 200 but never
#: running a value, or a device that is gone, or a lane never usable, keeps the edits so the user can retry.
PERSISTENT_ANSWERS = [
    pytest.param(RestoreConverged(attempts=1, active=None), True, id="converged"),
    pytest.param(RestoreUnconverged(REJECTED), False, id="unconverged"),
    pytest.param(RestoreUnavailable(REJECTED, {"net_device": GONE}), False, id="unavailable"),
    pytest.param(RestoreDeclined(error="no credentials", code="credentials_missing"), False, id="declined"),
]


@pytest.mark.parametrize(("persistent", "expected"), PERSISTENT_ANSWERS)
def test_a_soft_failed_persistent_apply_does_not_count_as_taken(persistent: RestoreResult, *, expected: bool) -> None:
    # daemon answers 200 but rejects the value (no exception) → apply reports
    # not-applied; staging must survive so the user can retry, not vanish
    report = ApplyReport(live=[], persistent=persistent, aftermath=PresetAftermath({}), switched=None)
    assert apply_succeeded(report) is expected


@pytest.mark.parametrize(
    ("apply", "expected"),
    [pytest.param(True, {}, id="applied"), pytest.param(False, {"title": "Renamed"}, id="staged")],
)
def test_successful_http_apply_clears_staging_that_was_present_before_it(
    http_client: TestClient, expected: dict[str, Any], *, apply: bool
) -> None:
    http_client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
    if apply:
        http_client.post("/api/config/apply")
    assert http_client.get("/api/config/pending").json()["http"] == expected


# --- unstaging: the stage body's optional `drop` member ------------------------


def test_dropped_http_field_leaves_no_entry_in_the_buffer(http_client: TestClient) -> None:
    http_client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
    http_client.post(
        "/api/config/stage",
        json={"live": {"shaper": {"value": "5"}}, "drop": {"http": ["title"]}},
    )
    assert "title" not in http_client.get("/api/config/pending").json()["http"]


def test_a_drop_of_a_never_staged_http_field_does_not_reject_the_call(http_client: TestClient) -> None:
    # a rejected call would also leave the buffer untouched, so acceptance is
    # pinned through the same call's own staged value landing
    http_client.post(
        "/api/config/stage",
        json={"http": {"title": "Renamed"}, "drop": {"http": ["channels"]}},
    )
    assert http_client.get("/api/config/pending").json()["http"]["title"] == "Renamed"


def test_dropping_a_never_staged_http_field_leaves_the_buffer_alone(http_client: TestClient) -> None:
    http_client.post("/api/config/stage", json={"http": {"title": "Renamed"}})
    http_client.post("/api/config/stage", json={"drop": {"http": ["channels"]}})
    assert http_client.get("/api/config/pending").json()["http"]["title"] == "Renamed"


def _live_pending_after_drop(
    client: TestClient, staged: dict[str, Any], dropped: dict[str, list[str]]
) -> dict[str, dict[str, str]]:
    """The live buffer after ``staged`` is staged and ``dropped`` is dropped from it in a later call."""
    client.post("/api/config/stage", json={"live": staged})
    client.post("/api/config/stage", json={"drop": {"live": dropped}})
    live: dict[str, dict[str, str]] = client.get("/api/config/pending").json()["live"]
    return live


def test_dropping_one_live_argument_keeps_the_other(api_client: TestClient) -> None:
    live = _live_pending_after_drop(api_client, {"filter": {"value": "1", "value1x": "2"}}, {"filter": ["value1x"]})
    assert live["filter"] == {"value": "1"}


def test_dropping_every_live_argument_removes_the_bucket(api_client: TestClient) -> None:
    live = _live_pending_after_drop(
        api_client, {"filter": {"value": "1", "value1x": "2"}}, {"filter": ["value", "value1x"]}
    )
    assert "filter" not in live


def test_a_drop_of_a_never_staged_live_key_does_not_reject_the_call(api_client: TestClient) -> None:
    api_client.post(
        "/api/config/stage",
        json={"live": {"shaper": {"value": "5"}}, "drop": {"live": {"filter": ["value"]}}},
    )
    assert api_client.get("/api/config/pending").json()["live"]["shaper"]["value"] == "5"


def test_dropping_a_never_staged_live_key_leaves_the_buffer_alone(api_client: TestClient) -> None:
    live = _live_pending_after_drop(api_client, {"shaper": {"value": "5"}}, {"filter": ["value"]})
    assert live == {"shaper": {"value": "5"}}


def test_dropping_an_absent_argument_keeps_the_staged_live_key(api_client: TestClient) -> None:
    live = _live_pending_after_drop(api_client, {"filter": {"value": "1"}}, {"filter": ["value1x"]})
    assert live["filter"] == {"value": "1"}


def test_restaging_a_live_key_replaces_its_whole_bucket(api_client: TestClient) -> None:
    api_client.post("/api/config/stage", json={"live": {"filter": {"value": "1", "value1x": "2"}}})
    api_client.post("/api/config/stage", json={"live": {"filter": {"value1x": "3"}}})
    assert api_client.get("/api/config/pending").json()["live"]["filter"] == {"value1x": "3"}


#: The Engine's list index of PCM and of SDM, which the chain fake serves as its mode.
PCM_INDEX = "1"
SDM_INDEX = "2"


def test_staging_the_mode_in_force_leaves_an_apply_with_nothing_to_apply(chain_api: Callable[..., TestClient]) -> None:
    client = chain_api(mode=SDM_INDEX)
    client.post("/api/config/stage", json={"live": {"mode": {"value": SDM_INDEX}}})
    assert client.post("/api/config/apply").json()["code"] == "nothing_staged"


def test_staging_the_other_mode_leaves_exactly_one_live_edit(chain_api: Callable[..., TestClient]) -> None:
    client = chain_api(mode=SDM_INDEX)
    client.post("/api/config/stage", json={"live": {"mode": {"value": PCM_INDEX}}})
    assert client.get("/api/config/pending").json()["live"] == {"mode": {"value": PCM_INDEX}}


def test_staging_the_other_mode_and_then_the_one_in_force_leaves_an_apply_with_nothing_to_apply(
    chain_api: Callable[..., TestClient],
) -> None:
    client = chain_api(mode=SDM_INDEX)
    client.post("/api/config/stage", json={"live": {"mode": {"value": PCM_INDEX}}})
    client.post("/api/config/stage", json={"live": {"mode": {"value": SDM_INDEX}}})
    assert client.post("/api/config/apply").json()["code"] == "nothing_staged"


def _save_with_the_daemon_down(client: TestClient, daemon: dict[str, Any]) -> Response:
    daemon["_down"] = True
    # nothing is staged, so the save rides an apply of the "(no preset)" switch
    resp: Response = client.post("/api/config/apply", json={"switch_to": "", "save": {"name": "Kept"}})
    return resp


def test_profile_save_when_the_daemon_goes_down_names_the_failed_read_by_code(
    http_client: TestClient, http_daemon: dict[str, Any]
) -> None:
    assert _save_with_the_daemon_down(http_client, http_daemon).json()["code"] == "daemon_read_failed"
