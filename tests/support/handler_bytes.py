"""An ``http.server`` handler as the in-process network's 8088 fake: the bytes of one request in, its answer's out."""

import functools
import http.client
import io
import socketserver
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler


def _serve_request(handler: BaseHTTPRequestHandler) -> None:
    """Read a request the in-process network wrote out, one request line then ``name: value`` lines, and run its method.

    ``http.server`` reads the headers with the email parser, which is most of what a request costs. The network's own
    bytes need none of that parser's tolerance, so they are split; everything after the headers is the handler's.
    """
    handler.requestline = handler.rfile.readline().decode("latin-1").rstrip("\r\n")
    handler.command, handler.path, _ = handler.requestline.split(" ")
    handler.headers = http.client.HTTPMessage()
    while line := handler.rfile.readline().decode("latin-1").rstrip("\r\n"):
        name, _, value = line.partition(": ")
        handler.headers[name] = value
    method = getattr(handler, f"do_{handler.command}", None)
    if method is None:
        handler.send_error(HTTPStatus.NOT_IMPLEMENTED)
    else:
        method()


def answer(handler: type[BaseHTTPRequestHandler], request: bytes) -> bytes:
    """The bytes ``handler`` writes for one HTTP/1.1 request, handed to it as bytes over an in-memory connection.

    No socket, no listener, no thread: the handler runs inline on the calling thread. Its client address is
    loopback-shaped, so its logging and ``address_string`` behave as on TCP. A handler that must wait is not served
    this way.
    """
    answering = handler.__new__(handler)
    answering.rfile = io.BytesIO(request)
    answering.wfile = out = io.BytesIO()
    answering.client_address = ("127.0.0.1", 0)
    answering.server = socketserver.BaseServer(("127.0.0.1", 0), handler)
    answering.handle()
    return out.getvalue()


def answering(handler: type[BaseHTTPRequestHandler]) -> Callable[[bytes], bytes]:
    """``handler`` as a function from request to answer; one that overrides ``handle`` still answers its own way."""
    whole = type(handler.__name__, (handler,), {"handle_one_request": _serve_request, "request_version": "HTTP/1.1"})
    return functools.partial(answer, whole)
