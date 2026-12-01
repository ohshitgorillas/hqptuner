"""Numeric limits selected from current daemon evidence."""

import math
from decimal import Decimal as DecimalValue
from typing import Literal, TypedDict

from hqptuner.conf.httpforms import FormField
from hqptuner.core.readings import Readings, Source
from hqptuner.engine.view import EngineView
from hqptuner.fields.model import BoundsSelector, Decimal, Field, FileSelector, Integer


class FileReading(TypedDict):
    """A File-domain value with its acquisition generation."""

    value: str
    generation: int


def _engine_current(readings: Readings, payload: str) -> bool:
    return readings.engine_stamp is not None and readings.source_stamp(Source.ENGINE, payload) == readings.engine_stamp


def current_engine_view(readings: Readings) -> EngineView:
    """Use only Engine inputs acquired in the current Engine generation."""
    return EngineView(
        state=readings.state if _engine_current(readings, "state") else None,
        status=readings.status if _engine_current(readings, "status") else None,
        enums=readings.enums if _engine_current(readings, "enums") else None,
        matrix_profiles=readings.matrix_profiles if _engine_current(readings, "matrix_profiles") else None,
    )


def off_chain(view: EngineView, row: Field) -> bool:
    """Whether the Engine has a chain loaded and the row belongs to the other one.

    An Engine whose chain is not known yet, or whose reading is not current, leaves every row on the chain.
    """
    live = row.live
    loaded = view.loaded_chain()
    return live is not None and live.chain is not None and loaded is not None and live.chain != loaded


def diverges(row: Field, engine_value: str | None, file_value: str | None) -> bool:
    """Compare the two source values in their shared File domain."""
    if engine_value is None or file_value is None:
        return False
    if not row.domain.accepts(engine_value) or not row.domain.accepts(file_value):
        return False
    if isinstance(row.domain, (Integer, Decimal)):
        return DecimalValue(engine_value) != DecimalValue(file_value)
    return engine_value != file_value


def _file_value(readings: Readings, selector: FileSelector) -> str | None:
    sources = {"file_config": readings.file_config, "engine": readings.engine}
    if selector.source in sources:
        return (sources[selector.source] or {}).get(selector.key)
    forms = {"config_form": readings.config_form, "matrix_form": readings.matrix_form}
    form = forms.get(selector.source)
    if form is None:
        return None
    value = next((item.get("value") for item in form["fields"] if item.get("name") == selector.key), None)
    if isinstance(value, bool):
        return str(int(value))
    return None if value is None else str(value)


def file_value(readings: Readings, row: Field) -> str | None:
    """Select the field's File-domain value independently of acquisition stamps."""
    selector = row.read.file if row.read is not None else None
    return None if selector is None else _file_value(readings, selector)


def file_reading(readings: Readings, row: Field) -> FileReading | None:
    """Select the retained File value and its own acquisition stamp."""
    selector = row.read.file if row.read is not None else None
    if selector is None:
        return None
    stamp = readings.source_stamp(Source.FILE, selector.source)
    value = file_value(readings, row)
    if stamp is None or value is None:
        return None
    return FileReading(value=value, generation=stamp.generation)


class FieldChoice(TypedDict):
    """One choice of a setting as the daemon's form lists it."""

    value: str
    label: str


def choices_of(readings: Readings, row: Field) -> list[FieldChoice]:
    """List the options of the config form's select of this name, in the form's order; empty without one."""
    form = readings.config_form
    if form is None:
        return []
    select = next((item for item in form["fields"] if item.get("name") == row.name and "options" in item), None)
    if select is None:
        return []
    return [FieldChoice(value=option["value"], label=option["label"]) for option in select["options"]]


class Bounds(TypedDict):
    """A complete numeric range reported by the daemon."""

    min: int | float
    max: int | float
    step: int | float


def _number(value: object) -> int | float | None:
    if isinstance(value, str) and Decimal().accepts(value):
        value = float(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return value if math.isfinite(value) else None


def _stood_in(reported: int | float | None, stated: int | float | None) -> int | float | None:
    return stated if reported is None else reported


def _bounds(evidence: FormField, selector: BoundsSelector) -> Bounds | None:
    minimum = _stood_in(_number(evidence.get("min")), selector.stated_min)
    maximum = _stood_in(_number(evidence.get("max")), selector.stated_max)
    step = _stood_in(_number(evidence.get("step")), selector.stated_step)
    if minimum is None or maximum is None or step is None:
        return None
    return Bounds(min=minimum, max=maximum, step=step)


def _current(readings: Readings, source: Source, payload: str) -> bool:
    stamp = readings.source_stamp(source, payload)
    if stamp is None:
        return False
    engine = readings.engine_stamp
    if engine is not None and stamp.generation != engine.generation:
        return False
    return source is Source.ENGINE or readings.file_read_current(payload)


def _evidence(readings: Readings, selector: BoundsSelector) -> FormField:
    if selector.source == "volume_range":
        limits = readings.volume_range or {}
        return FormField(min=limits.get("min"), max=limits.get("max"), step=limits.get("step"))
    forms = {"config_form": readings.config_form, "matrix_form": readings.matrix_form}
    form = forms.get(selector.source or "")
    if form is None:
        return {}
    return next((item for item in form["fields"] if item.get("name") == selector.key), FormField())


def _source_of(selector: BoundsSelector) -> Source:
    return Source.ENGINE if selector.source == "volume_range" else Source.FILE


def bounds_of(readings: Readings, row: Field) -> Bounds | None:
    """Read complete limits from the row's current, acquired bounds source."""
    selector = row.read.bounds if row.read is not None else None
    if selector is None or selector.source is None:
        return None
    if not _current(readings, _source_of(selector), selector.source):
        return None
    return _bounds(_evidence(readings, selector), selector)


type UnreadReason = Literal["source_not_current", "limits_incomplete", "no_source"]


def unread_reason(readings: Readings, row: Field) -> UnreadReason | None:
    """Say why a row that needs limits has none; None for a row that needs none or has them."""
    selector = row.read.bounds if row.read is not None else None
    if selector is None:
        return None
    if selector.source is None:
        return "no_source"
    if not _current(readings, _source_of(selector), selector.source):
        return "source_not_current"
    return None if _bounds(_evidence(readings, selector), selector) is not None else "limits_incomplete"


type BackendStanding = Literal["listed", "absent", "unknown"]
_BACKEND_PREFIX = {
    "alsa_": "alsa",
    "net_": "network",
    "asio_": "asio",
    "wasapi_": "wasapi",
    "coreaudio_": "coreaudio",
}


def backend_standing(readings: Readings, row: Field) -> BackendStanding:
    """Say whether the config form's backend select lists the backend a row belongs to.

    A row of no backend is listed. Before any config form is read no backend counts as listed, and that is unknown.
    """
    backend = next((name for prefix, name in _BACKEND_PREFIX.items() if row.name.startswith(prefix)), None)
    if backend is None:
        return "listed"
    form = readings.config_form
    if form is None:
        return "unknown"
    select = next((item for item in form["fields"] if item.get("name") == "backend"), None)
    options = [] if select is None else select.get("options", [])
    return "listed" if any(option["value"] == backend for option in options) else "absent"
