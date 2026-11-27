"""Application factory — shared state, the router mounts, and the SPA."""

import logging

from fastapi import APIRouter, FastAPI

from hqptuner.api import errors, push
from hqptuner.api.lifespan import make_lifespan
from hqptuner.api.push import PushFeed
from hqptuner.api.routes import (
    apply,
    audit,
    autopilot,
    config,
    connection,
    descriptions,
    discovery,
    favorites,
    livepreset,
    meter,
    narrowing,
    pending,
    stations,
    status,
    volume,
)
from hqptuner.api.routes.matrix import matrix, matrixmodes
from hqptuner.api.spa import mount_spa
from hqptuner.clock import Clock
from hqptuner.config import Config
from hqptuner.core.connection import ConnectionRecord, ConnectionStore, build_http_client, layer_onto_config
from hqptuner.core.manager import ConnectionManager
from hqptuner.core.pending import PendingStore
from hqptuner.metadata import StaticMetadata
from hqptuner.presets.store.descriptions import DescriptionStore
from hqptuner.presets.store.favorites import FavoriteStore
from hqptuner.presets.store.jsonfile import StoreCorruptError
from hqptuner.presets.store.narrowing import NarrowingStore

log = logging.getLogger(__name__)


# Every route module's router, included once for the life of the process. FastAPI builds a router's request and
# response validators on its first request and keeps them on the included router, so an app that takes these
# included routers as they are, rather than including the route modules again, builds no validator a previous app
# in the process already built.
_ROUTES = APIRouter()
for _router in (
    status.router,
    config.router,
    stations.router,
    apply.router,
    volume.router,
    pending.router,
    matrix.router,
    livepreset.router,
    favorites.router,
    descriptions.router,
    narrowing.router,
    matrixmodes.router,
    autopilot.router,
    discovery.router,
    connection.router,
    meter.router,
    push.router,
):
    _ROUTES.include_router(_router)


def _staging(manager: ConnectionManager, static: StaticMetadata) -> tuple[PendingStore, PushFeed]:
    """Build the staging buffer and the push feed, each wired to the other.

    The buffer tells the feed of every write to it, and the manager's readings of every move of the Engine view or the
    File readings; the feed reads the buffer back as its ``pending`` event.
    """

    def poke() -> None:
        feed.poke()

    store = PendingStore(on_change=poke)
    feed = PushFeed(push.sources(manager, static, store))
    manager.readings.on_change = poke
    return store, feed


def create_app(cfg: Config | None = None, clock: Clock | None = None) -> FastAPI:
    """Build the FastAPI app: shared state, the poll and metering background tasks, every router, and the SPA mount.

    Missing hqplayerd credentials are not fatal — the 8088 client is simply absent and the routes needing it 503.
    ``clock`` is what the manager and its lanes pace on; production takes the default.
    """
    cfg = cfg or Config()
    static = StaticMetadata(cfg.data_dir)
    # The saved connection record layers under the environment, so this runs before anything reads the three fields
    # it can move (core/connection.py).
    connections = ConnectionStore(cfg.connection_file)
    record: ConnectionRecord | None = None
    try:
        record = connections.read()
    except StoreCorruptError as exc:
        log.warning("%s — starting unconfigured", exc)
    layer_onto_config(cfg, record)
    http_client = build_http_client(cfg)
    if http_client is None:
        log.warning(
            "no hqplayerd credentials — /api/config/refresh unavailable until POST /api/connection carries a pair"
        )
    manager = ConnectionManager(cfg, http_client, clock)

    store, feed = _staging(manager, static)
    app = FastAPI(title="HQPTuner", lifespan=make_lifespan(cfg, manager, feed))
    errors.install(app)
    app.state.manager = manager
    app.state.config = cfg
    app.state.static = static
    app.state.connections = connections
    app.state.pending = store
    app.state.push = feed
    app.state.audit = manager.audit
    if manager.audit.enabled:
        # The audit router's routes as built once, mounted like _ROUTES: see there.
        app.router.routes.extend(audit.router.routes)
    app.state.favorites = FavoriteStore(cfg.favorites_file)
    app.state.descriptions = DescriptionStore(cfg.description_file, now=manager.clock.now)
    app.state.narrowing = NarrowingStore(cfg.narrowing_file)
    # One instance, not two: the prune on preset delete lives with the preset
    # operations, so the routes read the store that delete writes.
    app.state.matrix_modes = manager.presetops.matrix_modes
    # The routers as included on the shared parent, not included again: see _ROUTES.
    app.router.routes.extend(_ROUTES.routes)
    mount_spa(app, cfg)
    return app
