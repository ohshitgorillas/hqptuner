"""The config reading names each setting it leaves out of its fields, with the reason."""

import re
from typing import Any

import pytest
from realforms import config_form, real_config_html

from hqptuner.core.fieldreadings import config_reading
from hqptuner.core.pending import PendingSnapshot
from hqptuner.core.readings import Readings

GENERATION = 7
RELEASES = ("6.0.4", "6.2.1")


def form_html(release: str) -> str:
    return real_config_html(release)


def reading_over(html: str | None) -> dict[str, Any]:
    """Return the config reading over a form, or over no form at all."""
    readings = Readings()
    if html is not None:
        readings.take_file(generation=GENERATION, config_form=config_form(html))
    return dict(config_reading(readings, PendingSnapshot(live={}, http={}), GENERATION))


def reasons(reading: dict[str, Any]) -> dict[str, str]:
    return {item["name"]: item["reason"] for item in reading["unread"]}


def without_alsa(html: str) -> str:
    """Return the form with the ``alsa`` option and every ``alsa_*`` input removed, set to the combo backend."""
    html = re.sub(r'<option[^>]*value="alsa"[^>]*>.*?</option>', "", html, flags=re.DOTALL)
    html = re.sub(r'<select[^>]*name="alsa_[^"]*".*?</select>', "", html, flags=re.DOTALL)
    html = re.sub(r'<input[^>]*name="alsa_[^"]*"[^>]*>', "", html)
    return re.sub(r'(<option[^>]*value="combo")', r"\1 selected", html)


# Break: leave a setting with no daemon source out of the fields without naming it.
@pytest.mark.parametrize("release", RELEASES)
def test_a_setting_with_no_daemon_source_is_named(release: str) -> None:
    assert reasons(reading_over(form_html(release))).get("nblocks") == "no_source"


# Break: serve or name a setting whose source was never read as though it had been read.
@pytest.mark.parametrize("release", RELEASES)
def test_a_setting_whose_source_is_not_current_is_named(release: str) -> None:
    assert reasons(reading_over(form_html(release))).get("volume") == "source_not_current"


# Break: name a setting the form's limits already serve.
@pytest.mark.parametrize("release", RELEASES)
def test_a_served_setting_is_not_named(release: str) -> None:
    assert "channels" not in reasons(reading_over(form_html(release)))


# Break: serve a setting among the fields with empty limits instead of naming it.
@pytest.mark.parametrize("release", RELEASES)
def test_a_named_setting_is_not_served(release: str) -> None:
    reading = reading_over(form_html(release))
    assert set(reasons(reading)).isdisjoint(reading["fields"])


# Break: call a form that gives no complete limits a source that is not current.
def test_a_setting_the_form_gives_no_complete_limits_for_is_named() -> None:
    html = '<form method="post"><input type="number" name="gain_comp" min="-9" max="3"></form>'
    assert reasons(reading_over(html)).get("gain_comp") == "limits_incomplete"


# Break: name or serve a backend's settings the form's backend select does not list.
@pytest.mark.parametrize("release", RELEASES)
@pytest.mark.parametrize("listed", [True, False])
def test_a_backend_setting_shows_only_while_the_form_lists_its_backend(release: str, *, listed: bool) -> None:
    html = form_html(release) if listed else without_alsa(form_html(release))
    reading = reading_over(html)
    assert any(name.startswith("alsa_") for name in (*reading["fields"], *reasons(reading))) == listed


ALSA_ONLY = '<form method="post"><select name="backend"><option value="alsa" selected>ALSA</option></select></form>'
COREAUDIO_ONLY = (
    '<form method="post"><select name="backend"><option value="coreaudio" selected>CoreAudio</option></select></form>'
)


# Break: name a backend's settings before a form lists the backend, or name those of a backend it leaves out.
@pytest.mark.parametrize(
    ("html", "prefix", "named"),
    [
        (None, "alsa_", False),
        (ALSA_ONLY, "alsa_", True),
        (ALSA_ONLY, "asio_", False),
        (form_html("6.2.1"), "wasapi_", False),
        (ALSA_ONLY, "coreaudio_", False),
        (COREAUDIO_ONLY, "coreaudio_", True),
    ],
)
def test_a_backend_setting_is_named_only_once_the_form_lists_its_backend(
    html: str | None, prefix: str, *, named: bool
) -> None:
    assert any(name.startswith(prefix) for name in reasons(reading_over(html))) == named
