"""Form parser behavior against a captured live 6.0.4 /config page."""

import re
from pathlib import Path

import pytest
from narrow import present

from hqptuner.conf.formparse import MATRIX_ROW_RE, grouped_fields, parse_config_form
from hqptuner.conf.httpforms import FormField
from hqptuner.fields import query
from hqptuner.fields.model import Attr, Codec

FIXTURE = Path(__file__).parent.parent / "support" / "fixtures" / "config-form-6.0.4.html"
_HTML = FIXTURE.read_text()
_PARSED = parse_config_form(_HTML)
_FIELDS = {f["name"]: f for f in _PARSED["fields"] if f["name"] is not None}

# Every /config field the persistent write path can target, derived from
# the field register rather than hand-listed: a hand-kept subset stops covering
# the fields added after someone last remembered to widen it.
# The offline half of the version canary: this catches a parser regression
# against the frozen 6.0.4 capture, test_live_forms catches the daemon moving
# under us. post_*/matrix_* live on the /matrix form, not this one, and the
# asio/wasapi elements belong to a Windows daemon and the coreaudio element to a macOS one, whose forms a Linux
# capture lacks.
_LOCAL_BACKENDS = ("asio", "wasapi", "coreaudio")
_FORM_ATTRIBUTES = {
    name
    for name, location in query.located().items()
    if isinstance(location, Attr) and location.tag not in _LOCAL_BACKENDS
}
_FORM_CODECS = {query.kept_at(codec) for codec in (Codec.NET_DEVICE, Codec.FIXED_ENABLED, Codec.FIXED_LEVEL)}
OWNED_FIELDS = {name for name in _FORM_ATTRIBUTES | _FORM_CODECS if not name.startswith(("post_", "matrix_"))}


def test_all_owned_persistent_controls_are_parsed() -> None:
    assert set(_FIELDS) >= OWNED_FIELDS


def test_select_carries_every_option() -> None:
    assert {o["value"] for o in _FIELDS["backend"]["options"]} == {"alsa", "network", "combo"}


def test_number_field_carries_min_constraint() -> None:
    assert _FIELDS["channels"]["min"] == 2


def test_number_field_carries_max_constraint() -> None:
    assert _FIELDS["channels"]["max"] == 32


def test_number_field_carries_step_constraint() -> None:
    assert _FIELDS["gain_comp"]["step"] == 0.1


def test_profile_list_includes_the_default_base_configuration() -> None:
    assert "" in [o["value"] for o in present(_PARSED["profiles"])["options"]]


def _raw_wire_value(name: str, ftype: str) -> object:
    """Independent extraction from the raw document (not via the parser)."""
    if ftype == "select":
        block = present(re.search(rf'<select name="{name}".*?</select>', _HTML, re.DOTALL)).group(0)
        selected = re.search(r'<option value="([^"]*)"[^>]*\bselected\b', block)
        if selected:
            return selected.group(1)
        return present(re.search(r'<option value="([^"]*)"', block)).group(1)
    tag = present(re.search(rf'<input[^>]*name="{name}"[^>]*/?>', _HTML)).group(0)
    if ftype == "checkbox":
        return " checked" in tag
    value = re.search(r'value="([^"]*)"', tag)
    raw = value.group(1) if value else ""
    return float(raw) if ftype == "number" else raw


@pytest.mark.parametrize("name", sorted(_FIELDS), ids=str)
def test_parsed_value_matches_raw_document(name: str) -> None:
    field = _FIELDS[name]
    assert field["value"] == _raw_wire_value(name, field["type"])


def test_a_number_input_in_exponent_notation_parses_as_a_float() -> None:
    html = '<form method="post"><input type="number" name="n" value="2.5E-3"></form>'
    assert parse_config_form(html)["fields"][0]["value"] == 0.0025


def test_grouped_fields_places_the_third_matrix_row_field_under_index_2() -> None:
    fields = [FormField(name="source_0"), FormField(name="source_1"), FormField(name="source_2")]
    row2 = grouped_fields(fields, MATRIX_ROW_RE)[2]
    assert {f.get("name") for f in row2.values()} == {"source_2"}
