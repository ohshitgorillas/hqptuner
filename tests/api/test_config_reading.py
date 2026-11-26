"""The config route serves current field readings without HTTP management."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

import check_control_catalog
import httpx
import pytest
from fastapi import FastAPI
from virtual_clock import VirtualClock

from hqptuner.api.routes import config
from hqptuner.conf.formparse import parse_config_form, parse_matrix_form
from hqptuner.config import Config
from hqptuner.core.lifecycle import Fact
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.pending import PendingStore
from hqptuner.core.readings import Readings

CONFIG = "/api/config"
FILE_GENERATION = 17
TITLE = "fixture-title"
METADATA = ("profiles", "active_preset", "device_caps", "info", "release", "license", "app_version")
FIXTURES = Path(__file__).parent.parent / "support" / "fixtures"
SETTING_KEYS = {"engine", "file", "staged", "lane", "show", "restarts", "diverges", "bounds", "choices"}


def take_real_form(readings: Readings, release: str, kind: str) -> set[str]:
    html = (FIXTURES / f"{kind}-{'form-' if kind == 'config' else ''}{release}.html").read_text()
    if kind == "config":
        form = parse_config_form(html)
        readings.take_file(generation=FILE_GENERATION, config_form=form)
    else:
        form = parse_matrix_form(html)
        readings.take_file(generation=FILE_GENERATION, matrix_form=form)
    return {field["name"] for field in form["fields"] if field["type"] == "number" and field["name"] is not None}


@dataclass
class ConfigApp:
    client: httpx.AsyncClient
    manager: ConnectionManager
    pending: PendingStore

    async def reading(self) -> dict[str, Any]:
        response = await self.client.get(CONFIG)
        body: dict[str, Any] = response.json()
        return body

    async def field(self, name: str) -> dict[str, Any]:
        field: dict[str, Any] = (await self.reading()).get("fields", {}).get(name, {})
        return field


@pytest.fixture
async def config_app(tmp_path: Path) -> AsyncIterator[ConfigApp]:
    cfg = Config(backup_dir=tmp_path / "backups", preset_dir=tmp_path / "presets")
    manager = ConnectionManager(cfg, clock=VirtualClock())
    pending = PendingStore()
    app = FastAPI()
    app.state.manager = manager
    app.state.pending = pending
    app.include_router(config.router)
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield ConfigApp(client, manager, pending)
    finally:
        await manager.aclose()


# Break: require HTTP management or keep the legacy Snapshot envelope.
async def test_config_returns_the_direct_reading_with_unread_stores(config_app: ConfigApp) -> None:
    assert set(await config_app.reading()) == {"generation", "fields", "unread"}


# Break: use a File acquisition stamp as the response generation.
@pytest.mark.parametrize("reconnected", [False, True])
async def test_config_generation_tracks_the_lifecycle(config_app: ConfigApp, *, reconnected: bool) -> None:
    if reconnected:
        config_app.manager.phase.report(Fact.GETINFO_ANSWERED, config_app.manager.clock.monotonic())
        config_app.manager.phase.report(Fact.SOCKET_LOST, config_app.manager.clock.monotonic())
        config_app.manager.phase.report(Fact.GETINFO_ANSWERED, config_app.manager.clock.monotonic())
    config_app.manager.readings.take_file(generation=FILE_GENERATION, file_config={"title": TITLE})
    assert (await config_app.reading()).get("generation") == config_app.manager.phase.standing.generation


# Break: serialize the former form field instead of the shared setting reading.
async def test_config_setting_uses_the_fixed_field_shape(config_app: ConfigApp) -> None:
    assert set(await config_app.field("title")) == SETTING_KEYS


# Break: omit the source value or overwrite its stamp with the lifecycle generation.
@pytest.mark.parametrize("title", [TITLE, "fixture-next-title"])
async def test_config_serves_the_acquired_file_reading(config_app: ConfigApp, title: str) -> None:
    config_app.manager.readings.take_file(generation=FILE_GENERATION, file_config={"title": title})
    assert (await config_app.field("title")).get("file") == {"value": title, "generation": FILE_GENERATION}


# Break: compose with an empty pending buffer rather than the request's buffer.
@pytest.mark.parametrize("title", ["fixture-staged-a", "fixture-staged-b"])
async def test_config_serves_the_request_pending_buffer(config_app: ConfigApp, title: str) -> None:
    config_app.manager.readings.take_file(generation=FILE_GENERATION, file_config={"title": TITLE})
    config_app.pending.stage(live={}, http={"title": title})
    assert (await config_app.field("title")).get("staged") == title


# Break: keep a numeric control absent even after its daemon limits arrive.
async def test_config_numeric_control_waits_for_its_daemon_limits(config_app: ConfigApp) -> None:
    before = await config_app.reading()
    config_app.manager.readings.take_file(
        generation=FILE_GENERATION,
        config_form=parse_config_form(
            '<form method="post"><input type="number" name="gain_comp" min="-9" max="3" step="0.25"></form>'
        ),
    )
    after = await config_app.reading()
    assert ("gain_comp" in before.get("fields", {}), "gain_comp" in after.get("fields", {})) == (False, True)


# Break: remove displaced metadata or serve it outside the shared fields object.
@pytest.mark.parametrize("name", METADATA)
async def test_config_metadata_is_served_as_readonly_fields(config_app: ConfigApp, name: str) -> None:
    assert (await config_app.field(name)).get("readonly") is True


# Break: replace the recorded daemon info with a constant or omit its payload.
@pytest.mark.parametrize("product", ["fixture-daemon-a", "fixture-daemon-b"])
async def test_config_metadata_preserves_daemon_info(config_app: ConfigApp, product: str) -> None:
    config_app.manager.readings.info = {"product": product}
    assert (await config_app.field("info")).get("value") == {"product": product}


# Break: drop a number setting of the daemon's real form because its limits are incomplete.
@pytest.mark.parametrize("kind", ["config", "matrix"])
@pytest.mark.parametrize("release", ["6.0.4", "6.2.1"])
async def test_config_serves_every_number_input_of_the_real_forms_with_limits(
    config_app: ConfigApp, release: str, kind: str
) -> None:
    inputs = take_real_form(config_app.manager.readings, release, kind)
    fields = (await config_app.reading())["fields"]
    assert {name for name in inputs if fields.get(name, {}).get("bounds") is not None} == inputs


#: The drawers whose settings the page reads from other lanes than ``/api/config``.
OTHER_LANES = ("hardware", "speakers")
BACKEND_OF_PREFIX = {"alsa": "alsa", "net": "network", "asio": "asio", "wasapi": "wasapi"}


def _drawer_keys(node: object, found: set[str]) -> set[str]:
    if isinstance(node, dict):
        for name, value in node.items():
            if name == "key" and isinstance(value, str):
                found.add(value)
            elif name == "keys" and isinstance(value, list):
                found.update(item for item in value if isinstance(item, str))
            else:
                _drawer_keys(value, found)
    elif isinstance(node, list):
        for value in node:
            _drawer_keys(value, found)
    return found


@cache
def drawer_fields() -> frozenset[str]:
    """Every setting a drawer row of the page reads from ``/api/config``, by its catalog field."""
    schema, _local, modules = check_control_catalog.load_tables()
    keys: set[str] = set()
    for exports in modules.values():
        for drawer in check_control_catalog.drawers(exports):
            if drawer.get("id") not in OTHER_LANES:
                _drawer_keys(drawer, keys)
    return frozenset(entry.get("field") or key for key in keys if (entry := schema.get(key)) is not None)


def listed_backends(release: str) -> set[str]:
    form = parse_config_form((FIXTURES / f"config-form-{release}.html").read_text())
    backend = next(field for field in form["fields"] if field["name"] == "backend")
    return {option["value"] for option in backend["options"]}


# Break: drop a setting the page shows without serving it or naming it.
@pytest.mark.parametrize("release", ["6.0.4", "6.2.1"])
async def test_config_serves_or_names_every_setting_the_drawers_show(config_app: ConfigApp, release: str) -> None:
    take_real_form(config_app.manager.readings, release, "config")
    take_real_form(config_app.manager.readings, release, "matrix")
    reading = await config_app.reading()
    accounted = set(reading["fields"]) | {item["name"] for item in reading["unread"]}
    backends = listed_backends(release)
    shown = {
        name for name in drawer_fields() if BACKEND_OF_PREFIX.get(name.split("_")[0], next(iter(backends))) in backends
    }
    assert shown <= accounted
