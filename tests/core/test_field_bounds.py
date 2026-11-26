"""Numeric limits require complete, current evidence from their daemon source."""

import re
from functools import partial
from typing import Literal

import pytest
from realforms import config_form, matrix_form, real_config_html, real_matrix_html

from hqptuner.core.fieldvalues import Bounds, bounds_of
from hqptuner.core.readings import Readings
from hqptuner.fields import query
from hqptuner.fields.model import Field

GENERATION = 7
NEXT_GENERATION = 8
Constraint = Literal["min", "max", "step"]
LIMITS = ("min", "max", "step")
RANGE = {"min": "-61.5", "max": "4.25", "step": "0.25"}
RELEASES = ("6.0.4", "6.2.1")
STEEPNESS = {"min": 0.1, "max": 10, "step": 0.1}
CONFIG = real_config_html("6.2.1")
MATRIX = real_matrix_html("6.2.1")
GAIN_COMP = {"min": -12, "max": 0, "step": 0.1}
UNCARRIED = '<input type="number" name="{}" min="3" max="19" step="4">'


def take_form(readings: Readings, html: str = CONFIG, generation: int = GENERATION) -> None:
    readings.take_file(generation=generation, config_form=config_form(html))


def vary(attribute: Constraint, value: float | None, name: str = "gain_comp", html: str = CONFIG) -> str:
    """Return the real form with one limit of one input changed; None leaves the limit unread."""
    found = rf'(<input[^>]*name="{name}"[^>]*?) {attribute}="[^"]*"'
    return re.sub(found, rf'\1 data-{attribute}=""' if value is None else rf'\1 {attribute}="{value}"', html, count=1)


def take_real_forms(readings: Readings, release: str, config_html: str | None = None) -> None:
    readings.take_file(
        generation=GENERATION,
        config_form=config_form(config_html or real_config_html(release)),
        matrix_form=matrix_form(real_matrix_html(release)),
    )


def record_bounds(heard: list[Bounds | None], readings: Readings, row: Field) -> None:
    heard.append(bounds_of(readings, row))


# Break: return defaults or take a different field's constraints from the same form.
@pytest.mark.parametrize(
    ("name", "constraint", "expected"),
    [
        ("gain_comp", "min", -12),
        ("gain_comp", "max", 0),
        ("gain_comp", "step", 0.1),
        ("channels", "min", 2),
        ("channels", "max", 32),
        ("channels", "step", 1),
    ],
)
def test_form_bounds_use_the_selected_daemon_field(name: str, constraint: Constraint, expected: float) -> None:
    readings = Readings()
    take_form(readings)
    row = query.field(name)
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds[constraint] == expected


# Break: keep earlier limits after a successful daemon reread changes them.
@pytest.mark.parametrize("maximum", [9.5, 21.75])
def test_form_reread_replaces_the_reported_limit(maximum: float) -> None:
    readings = Readings()
    take_form(readings)
    take_form(readings, vary("max", maximum))
    row = query.field("gain_comp")
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds["max"] == maximum


# Break: use form or hard-coded volume limits instead of VolumeRange evidence.
@pytest.mark.parametrize(
    ("wire", "constraint", "expected"),
    [
        (RANGE, "min", -61.5),
        (RANGE, "max", 4.25),
        (RANGE, "step", 0.25),
        ({"min": "-39", "max": "2", "step": "0.5"}, "min", -39),
        ({"min": "-39", "max": "2", "step": "0.5"}, "max", 2),
        ({"min": "-39", "max": "2", "step": "0.5"}, "step", 0.5),
    ],
)
def test_volume_bounds_use_the_reported_range(wire: dict[str, str], constraint: Constraint, expected: float) -> None:
    readings = Readings()
    readings.take_engine(GENERATION, volume_range=wire)
    take_form(readings, CONFIG.replace('name="gain_comp"', 'name="volume"'))
    row = query.field("volume")
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds[constraint] == expected


# Break: fill a missing daemon constraint with a default or retained limit.
@pytest.mark.parametrize("missing", LIMITS)
def test_incomplete_form_evidence_withholds_previously_available_bounds(missing: Constraint) -> None:
    readings = Readings()
    take_form(readings)
    row = query.field("gain_comp")
    assert row is not None
    before = bounds_of(readings, row)
    take_form(readings, vary(missing, None))
    assert (before, bounds_of(readings, row)) == (GAIN_COMP, None)


# Break: withhold volume, or step it by another amount, when VolumeRange reports no step.
@pytest.mark.parametrize(
    ("wire", "expected"),
    [
        ({"min": "-61.5", "max": "4.25"}, {"min": -61.5, "max": 4.25, "step": 0.5}),
        ({"min": "-12", "max": "0"}, {"min": -12, "max": 0, "step": 0.5}),
    ],
)
def test_a_volume_range_without_a_step_steps_by_half_a_decibel(wire: dict[str, str], expected: Bounds) -> None:
    readings = Readings()
    readings.take_engine(GENERATION, volume_range=wire)
    row = query.field("volume")
    assert row is not None
    assert bounds_of(readings, row) == expected


# Break: invent a volume min or max, or retain an earlier missing range component.
@pytest.mark.parametrize("missing", ["min", "max"])
def test_incomplete_volume_evidence_withholds_previously_available_bounds(missing: str) -> None:
    readings = Readings()
    readings.take_engine(GENERATION, volume_range=RANGE)
    row = query.field("volume")
    assert row is not None
    before = bounds_of(readings, row)
    readings.take_engine(GENERATION, volume_range={key: value for key, value in RANGE.items() if key != missing})
    assert (before, bounds_of(readings, row)) == ({"min": -61.5, "max": 4.25, "step": 0.25}, None)


# Break: serve held volume limits after the current Engine view is broken.
def test_engine_break_withholds_last_known_volume_bounds() -> None:
    readings = Readings()
    readings.take_engine(GENERATION, volume_range=RANGE)
    row = query.field("volume")
    assert row is not None
    before = bounds_of(readings, row)
    readings.break_engine()
    assert (before, bounds_of(readings, row)) == ({"min": -61.5, "max": 4.25, "step": 0.25}, None)


# Break: treat retained range evidence as current after a partial next-generation read.
def test_new_engine_generation_withholds_unrenewed_volume_bounds() -> None:
    readings = Readings()
    readings.take_engine(GENERATION, volume_range=RANGE)
    row = query.field("volume")
    assert row is not None
    before = bounds_of(readings, row)
    readings.take_engine(NEXT_GENERATION, state={"state": "0"})
    assert (before, bounds_of(readings, row)) == ({"min": -61.5, "max": 4.25, "step": 0.25}, None)


# Break: invent limits for a numeric row whose descriptor has no daemon source.
# The real form never carries nblocks or cuda_dev, so their input is hand-written and added to it.
@pytest.mark.parametrize(
    ("name", "extra"),
    [("nblocks", UNCARRIED.format("nblocks")), ("cuda_dev", UNCARRIED.format("cuda_dev")), ("backend", "")],
)
def test_unrelated_form_constraints_cannot_supply_an_unbounded_descriptor(name: str, extra: str) -> None:
    readings = Readings()
    take_form(readings, CONFIG.replace("</form>", f"{extra}</form>", 1))
    bounded = query.field("gain_comp")
    row = query.field(name)
    assert bounded is not None
    assert row is not None
    assert (bounds_of(readings, bounded), bounds_of(readings, row)) == (GAIN_COMP, None)


# Break: expose retained form limits after their source is invalidated.
def test_file_invalidation_withholds_last_known_form_bounds() -> None:
    readings = Readings()
    take_form(readings)
    row = query.field("gain_comp")
    assert row is not None
    before = bounds_of(readings, row)
    readings.break_file("config_form")
    assert (before, bounds_of(readings, row)) == (GAIN_COMP, None)


# Break: consider a prior Engine generation's form limits current without rereading.
def test_new_engine_generation_withholds_unrenewed_form_bounds() -> None:
    readings = Readings()
    readings.take_engine(GENERATION, state={"state": "0"})
    take_form(readings)
    row = query.field("gain_comp")
    assert row is not None
    before = bounds_of(readings, row)
    readings.take_engine(NEXT_GENERATION, state={"state": "0"})
    assert (before, bounds_of(readings, row)) == (GAIN_COMP, None)


# Break: keep limits permanently unavailable after retiring a File source.
@pytest.mark.parametrize("maximum", [9.5, 21.75])
def test_fresh_form_evidence_restores_bounds_after_invalidation(maximum: float) -> None:
    readings = Readings()
    take_form(readings)
    readings.break_file("config_form")
    readings.take_engine(NEXT_GENERATION, state={"state": "0"})
    take_form(readings, vary("max", maximum), NEXT_GENERATION)
    row = query.field("gain_comp")
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds["max"] == maximum


# Break: supply limits before the daemon reports them.
@pytest.mark.parametrize("name", ["gain_comp", "volume"])
def test_numeric_bounds_wait_for_their_first_complete_report(name: str) -> None:
    readings = Readings()
    row = query.field(name)
    assert row is not None
    before = bounds_of(readings, row)
    take_form(readings)
    readings.take_engine(GENERATION, volume_range=RANGE)
    assert before != bounds_of(readings, row)


# Break: use the config form's same-named field instead of the descriptor's matrix source.
@pytest.mark.parametrize("maximum", [11.5, 17.25])
def test_matrix_bounds_ignore_conflicting_config_form_limits(maximum: float) -> None:
    readings = Readings()
    take_form(readings, CONFIG.replace('name="gain_comp"', 'name="post_bauer_level"'))
    html = vary("max", maximum, "post_bauer_level", MATRIX)
    readings.take_file(generation=GENERATION, matrix_form=matrix_form(html))
    row = query.field("post_bauer_level")
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds["max"] == maximum


# Break: retire numeric evidence without notifying subscribers that its bounds disappeared.
@pytest.mark.parametrize("maximum", [9.5, 21.75])
def test_bounds_subscribers_observe_file_evidence_invalidation(maximum: float) -> None:
    readings = Readings()
    row = query.field("gain_comp")
    assert row is not None
    heard: list[Bounds | None] = []
    readings.on_change = partial(record_bounds, heard, readings, row)
    take_form(readings, vary("max", maximum))
    readings.break_file("config_form")
    assert tuple(heard) == ({**GAIN_COMP, "max": maximum}, None)


# Break: suppress notification when an unchanged payload restores retired bounds evidence.
@pytest.mark.parametrize("maximum", [9.5, 21.75])
def test_bounds_subscribers_observe_unchanged_evidence_becoming_current(maximum: float) -> None:
    readings = Readings()
    html = vary("max", maximum)
    take_form(readings, html)
    readings.break_file("config_form")
    row = query.field("gain_comp")
    assert row is not None
    heard: list[Bounds | None] = []
    readings.on_change = partial(record_bounds, heard, readings, row)
    take_form(readings, html)
    assert tuple(heard) == ({**GAIN_COMP, "max": maximum},)


# Break: forget the newer generation when Engine ends and revive obsolete File limits.
@pytest.mark.parametrize("maximum", [9.5, 21.75])
def test_ending_newer_engine_view_does_not_revive_old_file_bounds(maximum: float) -> None:
    readings = Readings()
    html = vary("max", maximum)
    readings.take_engine(GENERATION, state={"state": "0"})
    take_form(readings, html)
    row = query.field("gain_comp")
    assert row is not None
    readings.take_engine(NEXT_GENERATION, state={"state": "0"})
    during_newer_view = bounds_of(readings, row)
    readings.break_engine()
    after_engine_ends = bounds_of(readings, row)
    take_form(readings, html, NEXT_GENERATION)
    after_fresh_file = bounds_of(readings, row)
    assert (during_newer_view, after_engine_ends, after_fresh_file) == (
        None,
        None,
        {**GAIN_COMP, "max": maximum},
    )


# Break: leave a field without limits because the form gives no step, or no min and max, or state the wrong ones.
@pytest.mark.parametrize("release", RELEASES)
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("channels", {"min": 2, "max": 32, "step": 1}),
        ("alsa_offset", {"min": 0, "max": 31, "step": 1}),
        ("alsa_bits", {"min": 0, "max": 32, "step": 1}),
        ("alsa_period", {"min": -1, "max": 250, "step": 1}),
        ("net_bits", {"min": 0, "max": 32, "step": 1}),
        ("net_period", {"min": -1, "max": 250, "step": 1}),
        ("fixed_volume", {"min": -60, "max": 0, "step": 0.1}),
        ("volume_max", {"min": -120, "max": 12, "step": 0.1}),
        ("volume_min", {"min": -120, "max": 0, "step": 0.1}),
        ("defaults_volume", {"min": -60, "max": 0, "step": 0.1}),
        ("post_loudness_lowsteep", STEEPNESS),
        ("post_loudness_highsteep", STEEPNESS),
    ],
)
def test_real_form_silence_is_filled_by_the_stated_limit(release: str, name: str, expected: Bounds) -> None:
    readings = Readings()
    take_real_forms(readings, release)
    row = query.field(name)
    assert row is not None
    assert bounds_of(readings, row) == expected


# Break: let a stated step override the one the daemon's form gives.
@pytest.mark.parametrize("step", [2, 5])
def test_the_forms_own_step_beats_the_stated_one(step: int) -> None:
    html = real_config_html("6.2.1")
    readings = Readings()
    take_real_forms(readings, "6.2.1", re.sub(r'(<input[^>]*name="channels")', rf'\1 step="{step}"', html))
    row = query.field("channels")
    assert row is not None
    bounds = bounds_of(readings, row)
    assert bounds is not None
    assert bounds["step"] == step
