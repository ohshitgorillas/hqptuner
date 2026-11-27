"""Junk-filter calibration capture stamps what it writes with the manager's clock.

The capture the cases read is made once for the process by ``tests/support/junkcal_capture.py``: the app built with
`junkcal_dir` set, on two fakes (a control daemon reporting the engine playing a 96 kHz source, and a 4322 stream of a
block and a quarter of one frame), paced on a virtual clock whose wall reads answer ``INSTANT``, an instant no run of
the suite happens at.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING, Any

from junkcal_capture import INSTANT

if TYPE_CHECKING:
    from pathlib import Path


def _rows(capture: Path) -> list[dict[str, Any]]:
    """Every row of every file in the capture directory."""
    return [json.loads(line) for path in capture.iterdir() for line in path.read_text().splitlines() if line]


def _digits(text: str) -> str:
    return "".join(filter(str.isdigit, text))


def test_capture_rows_are_stamped_with_the_managers_clock(junkcal_capture: Path) -> None:
    assert {datetime.fromisoformat(row["timestamp"]) for row in _rows(junkcal_capture)} == {INSTANT}


def test_capture_period_file_is_named_for_the_managers_clock(junkcal_capture: Path) -> None:
    assert {_digits(path.name) for path in junkcal_capture.iterdir()} == {_digits(INSTANT.strftime("%Y%m%dT%H%M%S"))}
