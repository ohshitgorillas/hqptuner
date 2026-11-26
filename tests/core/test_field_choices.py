"""A setting's reading carries the choices HQPlayer's own form lists for it."""

from pathlib import Path

import pytest

from hqptuner.conf.formparse import parse_config_form
from hqptuner.core.fieldreadings import config_reading
from hqptuner.core.fieldvalues import FieldChoice
from hqptuner.core.pending import PendingSnapshot
from hqptuner.core.readings import Readings

GENERATION = 7
EMPTY_PENDING = PendingSnapshot(live={}, http={})
FIXTURES = Path(__file__).parent.parent / "support" / "fixtures"
RELEASES = ("6.0.4", "6.2.1")
SELECTS = ("backend", "sdm_conversion", "integrator", "pcm_conversion")


def served(release: str) -> tuple[dict[str, list[FieldChoice]], dict[str, list[FieldChoice]]]:
    """Return each select's options as the form lists them, and each served reading's choices."""
    form = parse_config_form((FIXTURES / f"config-form-{release}.html").read_text())
    readings = Readings()
    readings.take_file(generation=GENERATION, config_form=form)
    fields = config_reading(readings, EMPTY_PENDING, GENERATION)["fields"]
    listed = {
        field["name"]: [FieldChoice(value=option["value"], label=option["label"]) for option in field["options"]]
        for field in form["fields"]
        if field["name"] in SELECTS
    }
    return listed, {name: fields[name]["choices"] for name in SELECTS}


# Break: sort, deduplicate or relabel the form's options, or serve another select's list.
@pytest.mark.parametrize("name", SELECTS)
@pytest.mark.parametrize("release", RELEASES)
def test_choices_are_the_forms_options_in_the_forms_order(release: str, name: str) -> None:
    listed, choices = served(release)
    assert choices[name] == listed[name]


# Break: serve a truncated or padded list, or invent one for a setting the form carries no select for.
@pytest.mark.parametrize(
    ("name", "count"),
    [("backend", 3), ("sdm_conversion", 3), ("integrator", 8), ("pcm_conversion", 14), ("gain_comp", 0)],
)
def test_choices_hold_every_option_the_live_form_lists_and_none_without_a_select(name: str, count: int) -> None:
    readings = Readings()
    readings.take_file(
        generation=GENERATION,
        config_form=parse_config_form((FIXTURES / "config-form-6.2.1.html").read_text()),
    )
    fields = config_reading(readings, EMPTY_PENDING, GENERATION)["fields"]
    assert len(fields[name]["choices"]) == count
