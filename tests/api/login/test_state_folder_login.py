"""A "save password" login on an install that names only its state folder, over the wire against the fake 8088 daemon.

The conftest guard's per-store variables stay as it set them; the case names its own state folder and passes no store
to ``Config``, so where the saved pair and the login secret land is the folder's doing alone.
"""

from pathlib import Path
from typing import Any

import pytest
from apps import ready_app

from hqptuner.config import Config

NEW_PAIR = {"username": "other", "password": "new"}


def test_a_save_password_login_keeps_the_pair_and_the_login_secret_in_a_state_folder_it_creates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, threaded_daemon_port: int, http_daemon: dict[str, Any]
) -> None:
    folder = tmp_path / "not-yet"
    monkeypatch.setenv("HQPTUNER_STATE_DIR", str(folder))
    cfg = Config(
        hqp_host="127.0.0.1",
        hqp_control_port=threaded_daemon_port,
        hqp_http_port=http_daemon["_port"],
        hqp_username="admin",
        hqp_password="pw",
    )
    with ready_app(cfg) as client:
        response = client.post("/api/login", json={**NEW_PAIR, "remember": True})
    saved = {"connection.json", "login-secret.key"}
    assert (response.status_code, saved & {path.name for path in folder.glob("*")}) == (200, saved)
