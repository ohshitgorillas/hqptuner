"""Each read of a page or a config file answers for what it was handed, whoever read it before.

A caller that changes its answer changes nothing for the next caller, and a page that changed reads as changed.
Pages and files are the daemon's own captures.
"""

import copy
from collections.abc import Callable
from pathlib import Path

import pytest
from narrow import present

from hqptuner.conf import presetconf
from hqptuner.conf.formparse import parse_config_form, parse_matrix_form, parse_speakers_form
from hqptuner.conf.httpforms import ConfigForm, FormField, MatrixForm, SelectOption, SpeakersForm
from hqptuner.conf.mac.macform import page_controls
from hqptuner.conf.mac.matrixform import parse_page

_FIXTURES = Path(__file__).parent.parent.parent / "support" / "fixtures"
_CONFIG = (_FIXTURES / "config-form-6.0.4.html").read_text()
_MATRIX = (_FIXTURES / "matrix-6.0.4.html").read_text()
_SPEAKERS = (_FIXTURES / "speakers-6.0.4.html").read_text()
_MAC_CONFIG = (_FIXTURES / "config-form-mac-6.3.2.html").read_text()
_MAC_MATRIX = (_FIXTURES / "matrix-mac-6.3.2.html").read_text()
_XML = (_FIXTURES / "hqplayerd-mac-6.3.2-before.xml").read_bytes()


def _reread[Source, Read](
    read: Callable[[Source], Read], source: Source, change: Callable[[Read], object]
) -> tuple[Read, Read]:
    """Return what ``source`` read as before one caller changed its answer, and what it reads as after."""
    answer = read(source)
    before = copy.deepcopy(answer)
    change(answer)
    return before, read(source)


def _options(fields: list[FormField]) -> list[SelectOption]:
    """Return the options of the first select among ``fields``."""
    return next(field["options"] for field in fields if "options" in field)


@pytest.mark.parametrize(
    "change",
    [
        lambda form: form["fields"].clear(),
        lambda form: form["fields"][0].update({"value": "changed"}),
        lambda form: _options(form["fields"]).clear(),
        lambda form: _options(form["fields"])[0].update({"value": "changed"}),
        lambda form: present(form["profiles"]).update({"value": "changed"}),
        lambda form: present(form["profiles"])["options"].clear(),
        lambda form: present(form["profiles"])["options"][0].update({"value": "changed"}),
    ],
    ids=["fields", "field", "options", "option", "profiles", "profile-options", "profile-option"],
)
def test_a_changed_config_form_leaves_the_next_read_of_the_page_as_it_was(
    change: Callable[[ConfigForm], object],
) -> None:
    before, after = _reread(parse_config_form, _CONFIG, change)
    assert after == before


@pytest.mark.parametrize(
    "change",
    [
        lambda form: form["fields"].clear(),
        lambda form: _options(form["fields"])[0].update({"value": "changed"}),
        lambda form: form["rows"].clear(),
        lambda form: form["rows"][0].update(process="changed"),
        lambda form: present(form["profiles"])["options"].clear(),
    ],
    ids=["fields", "option", "rows", "row", "profile-options"],
)
def test_a_changed_matrix_form_leaves_the_next_read_of_the_page_as_it_was(
    change: Callable[[MatrixForm], object],
) -> None:
    before, after = _reread(parse_matrix_form, _MATRIX, change)
    assert after == before


@pytest.mark.parametrize(
    "change",
    [lambda form: form["channels"].clear(), lambda form: form["channels"][0].update(level="changed")],
    ids=["channels", "channel"],
)
def test_a_changed_speakers_form_leaves_the_next_read_of_the_page_as_it_was(
    change: Callable[[SpeakersForm], object],
) -> None:
    before, after = _reread(parse_speakers_form, _SPEAKERS, change)
    assert after == before


def test_changed_mac_config_controls_leave_the_next_read_of_the_page_as_it_was() -> None:
    before, after = _reread(page_controls, _MAC_CONFIG, lambda controls: controls.clear())
    assert after == before


def test_changed_mac_matrix_controls_leave_the_next_read_of_the_page_as_it_was() -> None:
    before, after = _reread(parse_page, _MAC_MATRIX, lambda page: page.controls.clear())
    assert after == before


def test_changed_config_fields_leave_the_next_read_of_the_file_as_it_was() -> None:
    before, after = _reread(presetconf.read_config, _XML, lambda fields: fields.clear())
    assert after == before


def test_a_mac_config_page_that_changed_between_two_reads_reads_as_changed() -> None:
    page_controls(_MAC_CONFIG)
    changed = _MAC_CONFIG.replace('name="volume_max" value="-3"', 'name="volume_max" value="-9"')
    assert page_controls(changed)["volume_max"].sends == "-9"


def test_a_mac_matrix_page_that_changed_between_two_reads_reads_as_changed() -> None:
    parse_page(_MAC_MATRIX)
    changed = _MAC_MATRIX.replace('name="gain_0" value="0"', 'name="gain_0" value="4"')
    assert parse_page(changed).rows()[0]["gain"] == "4"
