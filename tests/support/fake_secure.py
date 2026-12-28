"""A fake HQPlayer that answers the encrypted 4321 commands from a table, and the Botan values both sides are held to.

The keys and ciphertexts are fixed (``fixtures/session_auth/botan.json``), so the fake computes nothing: the test
writes each command's answer, and the fake keeps what the client sent.
"""

import asyncio
import base64
import json
from collections.abc import AsyncIterator, Iterable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple
from xml.etree.ElementTree import Element

from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from defusedxml.ElementTree import fromstring
from virtual_deadline import VirtualDeadline

from hqptuner.engine.control import ControlClient
from hqptuner.engine.secure.sessionauth import AppIdentity, SecureSession, authenticate

XML = '<?xml version="1.0" encoding="UTF-8"?>'


class Vector(NamedTuple):
    """One text, its nonce and its ciphertext."""

    plain: str
    nonce: str
    sealed: str


_BOTAN = json.loads((Path(__file__).parent / "fixtures" / "session_auth" / "botan.json").read_text(encoding="utf-8"))

#: Each side's temporary public key and its signature.
KEYS: dict[str, str] = _BOTAN["login"]
TEXTS: dict[str, Vector] = {name: Vector(**row) for name, row in _BOTAN["texts"].items()}

APP = AppIdentity("com.example.tuner", Ed25519PrivateKey.from_private_bytes(b"\x01" * 32))
ENGINE_KEY = Ed25519PrivateKey.from_private_bytes(b"\x02" * 32).public_key()

LOGIN = "SessionAuthentication"
ACCEPTED_LOGIN = f'<{LOGIN} public_key="{KEYS["engine_public"]}" signature="{KEYS["engine_signature"]}"/>'


class FixedEntropy:
    """The fixture's temporary key, and its nonces in the order the test names them."""

    def __init__(self, vectors: Iterable[Vector] = ()) -> None:
        self._nonces = iter([base64.b64decode(vector.nonce) for vector in vectors])

    @staticmethod
    def exchange_key() -> ec.EllipticCurvePrivateKey:
        return ec.derive_private_key(int.from_bytes(b"\x03" * 32, "big"), ec.SECP256R1())

    def nonce(self) -> bytes:
        return next(self._nonces)


@dataclass
class SecureFake:
    """A connected client and every command the fake received over it, in order."""

    client: ControlClient
    received: list[Element] = field(default_factory=list)

    def sent(self, command: str) -> list[Element]:
        """The commands of this name, in order."""
        return [element for element in self.received if element.tag == command]

    async def login(self, vectors: Iterable[Vector] = ()) -> SecureSession:
        """Log in on the fixture's key, with these vectors' nonces to follow."""
        return await authenticate(self.client, APP, engine_key=ENGINE_KEY, entropy=FixedEntropy(vectors))


@asynccontextmanager
async def secure_fake(answers: Mapping[str, str]) -> AsyncIterator[SecureFake]:
    """Serve ``answers`` by command name on a loopback socket, with a client connected to it."""
    received: list[Element] = []

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while chunk := await reader.read(65536):
            command = fromstring(chunk.decode())
            received.append(command)
            writer.write(f"{XML}{answers[command.tag]}\n".encode())
            await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    client = ControlClient("127.0.0.1", int(server.sockets[0].getsockname()[1]), deadline=VirtualDeadline())
    try:
        await client.connect()
        yield SecureFake(client, received)
    finally:
        await client.close()
        server.close()
        await server.wait_closed()
