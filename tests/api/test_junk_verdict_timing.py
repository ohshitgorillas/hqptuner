"""When `GET /api/status` first serves a junk verdict, against how much transform time the stream has covered.

Each case builds the app on two fakes: a threaded control daemon whose `State`
reports the engine playing and whose `Status` carries a 96 kHz source, and a
4322 stream sending a fixed number of copies of one single-channel frame (a
`<4I3fI` header, four `f32` levels in dBFS, then the reals and the
imaginaries) and then holding the socket open. The frame's transform carries a
-60 dB floor and one 0 dB bin at ``SPUR_KHZ``, a persistent tone the spur rule
reads, and each frame covers a quarter of ``BLOCK_SECONDS``. A case advances
the clock one poll pass at a time until the reader has taken in every frame
the fake sent, then reads the recommendation once, so it concludes there is
none only after the whole stream has been read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import fake_metering
import pytest
from apps import live_app, served_ceiling_once_read
from conftest import spawn_threaded_daemon

from hqptuner.engine.metering import BLOCK_SECONDS

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from fastapi.testclient import TestClient

SOURCE_RATE = 96_000
SPUR_KHZ = 30.0
TRANSFORM_TIME = BLOCK_SECONDS / 4

#: What `State` reports while the engine is playing.
PLAYING = "2"

#: Frames the fake sends: three quarters of a block, and a block and a quarter.
SHORT_OF_A_BLOCK = 3
PAST_A_BLOCK = 5

#: Poll passes a case waits for the reader to take in every frame before the fixture fails.
POLLS = 20


SPUR_FRAME = fake_metering.spur_frame(source_rate=SOURCE_RATE, spur_khz=SPUR_KHZ, transform_time=TRANSFORM_TIME)


@pytest.fixture
def streaming(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[int], TestClient]]:
    """The REST surface on a playing daemon and a 4322 stream of ``frames`` spur frames; torn down clients first,
    so each reader hangs up before the fakes behind it close."""
    fakes: list[Iterator[int]] = []
    apps: list[Iterator[TestClient]] = []

    def build(frames: int) -> TestClient:
        daemon = spawn_threaded_daemon({"state": PLAYING, "_metadata": f'<metadata samplerate="{SOURCE_RATE}"/>'})
        stream = fake_metering.spawn(SPUR_FRAME, frames=frames)
        fakes.extend([daemon, stream])
        control_port = next(daemon)
        monkeypatch.setenv("HQPTUNER_HQP_METERING_PORT", str(next(stream)))
        app = live_app(control_port, tmp_path)
        apps.append(app)
        return next(app)

    yield build
    for app in reversed(apps):
        next(app, None)
    for fake in fakes:
        next(fake, None)


@pytest.mark.parametrize(
    ("frames", "ceiling"),
    [(SHORT_OF_A_BLOCK, None), (PAST_A_BLOCK, SPUR_KHZ)],
    ids=["before the block closes", "once a block has closed"],
)
def test_status_serves_a_junk_verdict_only_once_a_block_has_closed(
    streaming: Callable[[int], TestClient], frames: int, ceiling: float | None
) -> None:
    assert served_ceiling_once_read(streaming(frames), frames, POLLS) == ceiling
