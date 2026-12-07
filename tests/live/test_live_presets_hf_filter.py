"""Applying a live snapshot saved with an HF filter, end to end through the REST routes.

A saved live snapshot holds no HF filter, but one saved before that carries a
`junk_filter`. Its stored position could name a different filter on the engine
it is applied to, so apply leaves the engaged HF filter as it is and applies
the rest. The fake serves the HQPlayer 6.3 list, where positions and values
differ, with `20k lp` (position 3) engaged.
"""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_ENGAGED = "3"
_OLDER = {"chain": "pcm", "fields": {"junk_filter": "1", "adaptive_volume": "1"}, "names": {}}


@pytest.fixture
def applied(chain_api: Callable[..., TestClient], tmp_path: Path) -> dict[str, str]:
    """The engine's State after applying the older record on the 6.3 list with `20k lp` engaged."""
    (tmp_path / "live-presets.json").write_text(json.dumps({"schema": 1, "presets": {"Older": _OLDER}}))
    client = chain_api(_junk_build="6.3", filter_junk=_ENGAGED)
    client.post("/api/livepresets/Older/apply")
    state: dict[str, str] = client.get("/api/state").json()["data"]
    return state


def test_an_older_snapshot_leaves_the_engaged_hf_filter_as_it_is(applied: dict[str, str]) -> None:
    assert applied["filter_junk"] == _ENGAGED


def test_an_older_snapshot_still_applies_its_other_settings(applied: dict[str, str]) -> None:
    assert applied["adaptive"] == "1"
