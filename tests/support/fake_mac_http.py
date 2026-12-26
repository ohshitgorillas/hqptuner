"""Fake Mac hqplayerd 8088 daemon, serving the pages captured from 6.3.2 (docs/protocol.md §3.6).

It answers from tables: the pages are the captures as they are, and each ``POST /config`` replaces the local
``hqplayerd.xml`` with the next of the files the test supplied, the last one standing for every later post. What a
post made of the file is the test's to say, never derived from the body here. A Mac daemon serves neither
``/backup/settings.zip`` nor ``/restore``, so both answer 404.
"""

import contextlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qsl

import fake_http

_FIXTURES = Path(__file__).parent / "fixtures"
#: The captured page: its device list lacks the configured ``coreaudio`` device, and its ``net_device`` list is empty.
CONFIG_PAGE = (_FIXTURES / "config-form-mac-6.3.2.html").read_text()
#: The config file before and after the captured browser save, which switched the output device and blanked the
#: network one.
BEFORE_XML = (_FIXTURES / "hqplayerd-mac-6.3.2-before.xml").read_bytes()
AFTER_XML = (_FIXTURES / "hqplayerd-mac-6.3.2-after.xml").read_bytes()


@dataclass
class MacDaemon:
    """One fake's pages, the files its ``/config`` posts write, and every post it was sent."""

    config_file: Path
    writes: Sequence[bytes]
    config_page: str = CONFIG_PAGE
    #: The ``/config`` page once something was posted, where a device came or went meanwhile; None for the same page.
    page_after: str | None = None
    #: The statuses the ``/config`` page is refused with, one a read, once something was posted: a restarting daemon.
    refusals: list[int] = field(default_factory=list)
    port: int = 0
    #: Every POST in arrival order: its path and its urlencoded fields, blank ones included.
    posts: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def paths(self) -> list[str]:
        return [path for path, _ in self.posts]

    def bodies(self) -> list[dict[str, str]]:
        return [body for path, body in self.posts if path == "/config"]

    def answer(self, path: str) -> tuple[int, str]:
        if path == "/config" and self.bodies() and self.refusals:
            return self.refusals.pop(0), ""
        pages = {
            "/config": self.config_page if self.page_after is None or not self.bodies() else self.page_after,
            "/matrix": (_FIXTURES / "matrix-mac-6.3.2.html").read_text(),
            "/speakers": (_FIXTURES / "speakers-6.0.4.html").read_text(),
        }
        return (200, pages[path]) if path in pages else (404, "")

    def take(self, path: str, raw: bytes) -> int:
        """Record one post, write the file it leaves behind, and return the status it is answered with."""
        if path != "/config":
            self.posts.append((path, {}))
            return 404
        self.posts.append((path, dict(parse_qsl(raw.decode(), keep_blank_values=True))))
        self.config_file.write_bytes(self.writes[min(len(self.bodies()), len(self.writes)) - 1])
        return 200


def _handler(mac: MacDaemon) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._answer(*mac.answer(self.path))

        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            self._answer(mac.take(self.path, raw), "<html></html>")

        def _answer(self, status: int, body: str) -> None:
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *_: object) -> None:
            pass

    return Handler


def serve(mac: MacDaemon, served: contextlib.ExitStack) -> MacDaemon:
    """Serve ``mac`` on the in-process network until ``served`` closes, its port filled in."""
    st = served.enter_context(contextlib.contextmanager(fake_http.spawn)({}, handler=_handler(mac), in_process=True))
    mac.port = st["_port"]
    return mac
