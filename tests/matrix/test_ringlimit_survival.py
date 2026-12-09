"""Every HQPTuner write that touches the live ``<matrix>`` keeps its 6.3
``ringlimit``, and adds none to a matrix that has none.

The snapshots are rendered by the fake daemon's own config renderer, and the
live ``ringlimit`` is read back through the fake's independent adopter, which
takes an absent attribute as absent. Each path runs twice, once with a
fractional value no default produces and once with none, and must read back
what it started with, so a writer that dropped, rewrote or invented the
attribute fails one of the two.
"""

import json

import pytest
from fake_config_xml import adopt_cfg, cfg_xml
from fake_http import state

from hqptuner.conf import presetconf

#: The live matrix with a ringlimit, and without one.
RINGLIMITS = pytest.mark.parametrize("ringlimit", ["3.125", None])


def snapshot(**overrides: object) -> bytes:
    """A config the fake daemon would serve, with ``overrides`` on its state."""
    return cfg_xml(state(**overrides))


def live_ringlimit(xml: bytes) -> str | None:
    """The ``ringlimit`` a daemon re-reading ``xml`` would run with."""
    st = state()
    adopt_cfg(st, xml)
    ringlimit: str | None = st["matrix_ringlimit"]
    return ringlimit


# --- a change to another matrix setting ---------------------------------------


@RINGLIMITS
def test_a_matrix_setting_change_leaves_the_ringlimit_as_it_was(ringlimit: str | None) -> None:
    applied = presetconf.apply_edits(snapshot(matrix_engine="0", matrix_ringlimit=ringlimit), {"matrix_engine": "1"})
    assert live_ringlimit(applied) == ringlimit


# --- a pipeline edit -----------------------------------------------------------


@RINGLIMITS
def test_a_pipeline_edit_leaves_the_ringlimit_as_it_was(ringlimit: str | None) -> None:
    rows = json.dumps([{"source": "1", "gain": "-4.5", "gainunit": "dB", "mixdown": "0", "process": ""}])
    applied = presetconf.apply_edits(snapshot(matrix_ringlimit=ringlimit), {"matrix_pipelines": rows})
    assert live_ringlimit(applied) == ringlimit


# --- a post-processing edit ----------------------------------------------------


@RINGLIMITS
def test_a_post_processing_edit_leaves_the_ringlimit_as_it_was(ringlimit: str | None) -> None:
    applied = presetconf.apply_edits(snapshot(matrix_ringlimit=ringlimit), {"post_bauer_frequency": "850"})
    assert live_ringlimit(applied) == ringlimit


# --- an apply that materializes the running matrix profile ---------------------

#: A saved "Night" whose rows and chain differ from the live matrix's, carrying
#: no ringlimit of its own.
NIGHT = {
    "rows": [{"gain": "-7", "mixdown": "0", "process": "", "source": "1"}],
    "plugins": [{"type": "bauer", "enabled": "1", "frequency": "300", "preset": "default", "level": "4.5"}],
}
LIVE_ROWS = [
    {"gain": "-2", "mixdown": "0", "process": "", "source": "0"},
    {"gain": "-2", "mixdown": "1", "process": "", "source": "1"},
]


@RINGLIMITS
def test_materializing_the_running_profile_leaves_the_ringlimit_as_it_was(ringlimit: str | None) -> None:
    xml = snapshot(matrix_ringlimit=ringlimit, _pipelines=LIVE_ROWS, _profiles={"Night": NIGHT})
    applied = presetconf.apply_edits(xml, {"title": "Renamed"}, profile="Night")
    assert live_ringlimit(applied) == ringlimit
