"""Fake Mac hqplayerd 8088 daemon, serving the pages captured from 6.3.2 (docs/protocol.md §3.6).

It answers from tables: the pages are the captures as they are, or the ones a test wrote out, and each ``POST /config``
replaces the local ``hqplayerd.xml`` with the next of the files the test supplied, the last one standing for every later
post. A post to ``/matrix`` or one of its profile routes leaves the next ``Left`` the test supplied, the last one
standing likewise, and a post to ``/config/profile/save`` or ``/config/profile/delete`` the next ``/config`` page. What
a post made of the file or a page is the test's to say, never derived from the body here. A Mac daemon
serves neither ``/backup/settings.zip`` nor ``/restore``, so both answer 404.
"""

import contextlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qsl

import fake_http

_FIXTURES = Path(__file__).parent / "fixtures"
#: The captured page: its device list lacks the configured ``coreaudio`` device, and its ``net_device`` list is empty.
CONFIG_PAGE = (_FIXTURES / "config-form-mac-6.3.2.html").read_text()
#: The captured ``/matrix`` page: two rows, no matrix configured, the two stock profiles listed.
MATRIX_PAGE = (_FIXTURES / "matrix-mac-6.3.2.html").read_text()
#: The config file before and after the captured browser save, which switched the output device and blanked the
#: network one.
BEFORE_XML = (_FIXTURES / "hqplayerd-mac-6.3.2-before.xml").read_bytes()
AFTER_XML = (_FIXTURES / "hqplayerd-mac-6.3.2-after.xml").read_bytes()
_SPEAKERS_PAGE = (_FIXTURES / "speakers-6.0.4.html").read_text()

MATRIX_ROUTES = ("/matrix", "/matrix/save", "/matrix/delete")
PROFILE_ROUTES = ("/config/profile/save", "/config/profile/delete")

#: A page, or the pages served in turn: seconds since the post that left them (since the start for the first ones) ->
#: the page from then on. An empty page is a daemon that does not serve it.
Pages = str | Mapping[float, str]


@dataclass(frozen=True)
class Left:
    """What one post to a matrix route leaves behind: the config file and the ``/matrix`` page, None for as it was."""

    xml: bytes | None = None
    page: Pages | None = None


@dataclass(frozen=True)
class Post:
    """One post as it arrived: its fields, and the ``(filename, bytes)`` parts of each file input."""

    path: str
    fields: dict[str, str]
    files: dict[str, list[tuple[str, bytes]]] = field(default_factory=dict)
    multipart: bool = False


@dataclass
class MacDaemon:
    """One fake's pages, the files its posts write, and every post it was sent."""

    config_file: Path
    writes: Sequence[bytes]
    config_page: str = CONFIG_PAGE
    #: The ``/config`` page a ``/config`` post leaves behind, where a device came or went meanwhile; None for the same.
    page_after: str | None = None
    #: The ``/config`` page each post to a profile route leaves behind, in order; none for the same page.
    profile_pages: Sequence[str] = ()
    #: The statuses the first posts to a profile route are answered with though the daemon took them: a lost answer.
    profile_answers: list[int] = field(default_factory=list)
    #: The statuses the ``/config`` page is refused with, one a read, once something was posted: a restarting daemon.
    refusals: list[int] = field(default_factory=list)
    port: int = 0
    #: Every POST in arrival order.
    posts: list[Post] = field(default_factory=list)
    #: What each post to a matrix route leaves behind, in order.
    leaves: Sequence[Left] = (Left(),)
    matrix_page: Pages = MATRIX_PAGE
    #: The ``/matrix`` page a ``/config`` post leaves behind; None for the same page.
    matrix_after_config: Pages | None = None
    now: Callable[[], float] = lambda: 0.0
    since: float = 0.0

    def paths(self) -> list[str]:
        return [post.path for post in self.posts]

    def sent(self, path: str) -> list[Post]:
        return [post for post in self.posts if post.path == path]

    def bodies(self) -> list[dict[str, str]]:
        return [post.fields for post in self.sent("/config")]

    def answer(self, path: str) -> tuple[int, str]:
        if path == "/config" and self.posts and self.refusals:
            return self.refusals.pop(0), ""
        pages = {
            "/config": self.config_page,
            "/matrix": self._matrix(),
            "/speakers": _SPEAKERS_PAGE,
        }
        if path not in pages:
            return 404, ""
        return (200, pages[path]) if pages[path] else (503, "")

    def _matrix(self) -> str:
        if isinstance(self.matrix_page, str):
            return self.matrix_page
        passed = self.now() - self.since
        return self.matrix_page[max(after for after in self.matrix_page if after <= passed)]

    def _turn(self, page: Pages | None) -> None:
        if page is not None:
            self.matrix_page, self.since = page, self.now()

    def take(self, path: str, raw: bytes, content_type: str) -> int:
        """Record one post, leave behind what the test says it does, and return the status it is answered with."""
        self.posts.append(_read(path, raw, content_type))
        if path == "/config":
            self.config_file.write_bytes(self.writes[min(len(self.bodies()), len(self.writes)) - 1])
            self._turn(self.matrix_after_config)
            self.config_page = self.config_page if self.page_after is None else self.page_after
        elif path in MATRIX_ROUTES:
            count = sum(post.path in MATRIX_ROUTES for post in self.posts)
            left = self.leaves[min(count, len(self.leaves)) - 1]
            if left.xml is not None:
                self.config_file.write_bytes(left.xml)
            self._turn(left.page)
        elif path in PROFILE_ROUTES:
            count = sum(post.path in PROFILE_ROUTES for post in self.posts)
            if self.profile_pages:
                self.config_page = self.profile_pages[min(count, len(self.profile_pages)) - 1]
            return self.profile_answers.pop(0) if self.profile_answers else 200
        else:
            return 404
        return 200


def _read(path: str, raw: bytes, content_type: str) -> Post:
    """Read a post's body; a multipart part with a type of its own is a file, any other is a text field."""
    if not content_type.startswith("multipart/form-data"):
        return Post(path, dict(parse_qsl(raw.decode("latin-1"), keep_blank_values=True)))
    message = BytesParser().parsebytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + raw)
    post = Post(path, {}, multipart=True)
    for part in message.walk():
        name = part.get_param("name", header="content-disposition")
        content = part.get_payload(decode=True)
        if not isinstance(name, str) or not isinstance(content, bytes):
            continue
        if part["Content-Type"] is None:
            post.fields[name] = content.decode()
        else:
            post.files.setdefault(name, []).append((part.get_filename(""), content))
    return post


def _handler(mac: MacDaemon) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self._answer(*mac.answer(self.path))

        def do_POST(self) -> None:
            raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            self._answer(mac.take(self.path, raw, self.headers.get("Content-Type", "")), "<html></html>")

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
