"""Hardware answers land in every station HQPTuner's store holds.

The answers arrive as ``<engine>`` attribute overrides. Writing them sets those attributes in each stored file and
leaves every other byte of it as it was. One station that cannot be written does not stop the rest, and the result
names each station's outcome.
"""

import re
from pathlib import Path

import fake_http
import pytest
from fake_config_xml import cfg_xml

from hqptuner.conf import engineconf
from hqptuner.core import stationhardware
from hqptuner.core.stationhardware import Outcome, StationHardware
from hqptuner.presets.store.presets import PresetStore

OVERRIDES = {"cuda": "convolution", "multicore": "0"}
ON_OTHER = cfg_xml(fake_http.state(title="Den", cuda="1", multicore="1"))
ALREADY = cfg_xml(fake_http.state(title="Office", cuda="convolution", multicore="0"))
#: A saved file with no ``<engine>`` element to write the answers onto.
NO_ENGINE = b"<hqplayerd><title value='Broken'/></hqplayerd>"


@pytest.fixture
def store(tmp_path: Path) -> PresetStore:
    held = PresetStore(tmp_path / "presets")
    held.save("Den", ON_OTHER)
    held.save("Office", ALREADY)
    return held


def without_hardware(xml: bytes) -> bytes:
    """``xml`` with the overridden attributes cut out, which is everything a hardware write must leave alone."""
    return re.sub(rb'\s(?:%s)="[^"]*"' % b"|".join(a.encode() for a in OVERRIDES), b"", xml)


def hardware_of(xml: bytes) -> dict[str, str]:
    """The overridden attributes ``xml``'s ``<engine>`` holds."""
    return {attr: value for attr, value in engineconf.read_engine_attrs(xml).items() if attr in OVERRIDES}


def test_every_stored_station_reads_the_answers_afterwards(store: PresetStore) -> None:
    stationhardware.write_everywhere(store, OVERRIDES)
    assert {name: hardware_of(store.read(name)) for name in store.names()} == {"Den": OVERRIDES, "Office": OVERRIDES}


def test_a_hardware_write_leaves_every_other_byte_of_each_station_as_it_was(store: PresetStore) -> None:
    before = {name: without_hardware(store.read(name)) for name in store.names()}
    stationhardware.write_everywhere(store, OVERRIDES)
    assert {name: without_hardware(store.read(name)) for name in store.names()} == before


def test_the_result_names_each_stations_outcome(store: PresetStore) -> None:
    store.save("Broken", NO_ENGINE)
    outcomes = {o.name: o.outcome for o in stationhardware.write_everywhere(store, OVERRIDES)}
    assert outcomes == {"Broken": Outcome.FAILED, "Den": Outcome.WRITTEN, "Office": Outcome.UNCHANGED}


def test_a_station_that_cannot_be_written_does_not_stop_the_others(store: PresetStore) -> None:
    store.save("Broken", NO_ENGINE)
    stationhardware.write_everywhere(store, OVERRIDES)
    assert hardware_of(store.read("Den")) == OVERRIDES


def test_a_failed_outcome_carries_the_reason(store: PresetStore) -> None:
    store.save("Broken", NO_ENGINE)
    failed = [o for o in stationhardware.write_everywhere(store, OVERRIDES) if o.outcome is Outcome.FAILED]
    assert failed == [StationHardware("Broken", Outcome.FAILED, "no <engine> element in config XML")]


def test_answers_every_stored_station_already_holds_are_written_to_none(store: PresetStore) -> None:
    store.delete("Den")
    store.save("Studio", ALREADY)
    outcomes = {o.name: o.outcome for o in stationhardware.write_everywhere(store, OVERRIDES)}
    assert outcomes == {"Office": Outcome.UNCHANGED, "Studio": Outcome.UNCHANGED}
