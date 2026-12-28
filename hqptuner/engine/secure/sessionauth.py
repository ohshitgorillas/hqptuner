"""The encrypted session HQPlayer opens over the Control API (TCP 4321) to an app registered with Signalyst.

The app and the engine each send a temporary P-256 public key signed with their own Ed25519 key, and both derive one
session key from the pair, as the published hqp-control source does. No part of the app calls this: the
app key and app id are the caller's to supply.
"""

import base64
import hashlib
import secrets
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Protocol

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from hqptuner.engine.control import ControlClient
from hqptuner.engine.controlerrors import ControlError

#: HQPlayer's own signing key, as the published hqp-control source embeds it.
HQPLAYER_KEY = Ed25519PublicKey.from_public_bytes(base64.b64decode("/4K7uJwC21X9M/uT5pr+Ss3TW18kKzqmzisHTzR/lMs="))

KEY_BYTES = 32
NONCE_BYTES = 12


class EngineUnverifiedError(ControlError):
    """The engine's half of the login does not verify against HQPlayer's signing key."""

    code = "engine_unverified"

    def __init__(self) -> None:
        """Carry the code alone."""
        super().__init__(self.code)


class SealedTextUnreadableError(ControlError):
    """Encrypted text from the engine does not decrypt under the session key."""

    code = "sealed_text_unreadable"

    def __init__(self) -> None:
        """Carry the code alone."""
        super().__init__(self.code)


@dataclass(frozen=True)
class AppIdentity:
    """What Signalyst registers an app by: its reverse-domain id and its Ed25519 signing key."""

    app_id: str
    signing_key: Ed25519PrivateKey


class Entropy(Protocol):
    """Where a session's one-time values come from. Every value it hands out must be fresh."""

    def exchange_key(self) -> ec.EllipticCurvePrivateKey:
        """Return a temporary P-256 key for one login."""
        ...

    def nonce(self) -> bytes:
        """Return ``NONCE_BYTES`` bytes for one message."""
        ...


class SystemEntropy:
    """The operating system's random source."""

    @staticmethod
    def exchange_key() -> ec.EllipticCurvePrivateKey:
        """Generate a temporary P-256 key."""
        return ec.generate_private_key(ec.SECP256R1())

    @staticmethod
    def nonce() -> bytes:
        """Draw a random nonce."""
        return secrets.token_bytes(NONCE_BYTES)


def _wire(data: bytes) -> str:
    """Render bytes as the wire carries them."""
    return base64.b64encode(data).decode("ascii")


def _signed_digest(public_value: bytes) -> bytes:
    """Return what a signature covers: both sides sign the SHA-256 digest of the public value, not the value."""
    return hashlib.sha256(public_value).digest()


def _login(app: AppIdentity, public_key: ec.EllipticCurvePublicKey) -> str:
    """Build the login command, carrying ``public_key`` signed by the app."""
    public_value = public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    signature = app.signing_key.sign(_signed_digest(public_value))
    attributes = {"client_id": app.app_id, "public_key": _wire(public_value), "signature": _wire(signature)}
    return ET.tostring(ET.Element("SessionAuthentication", attributes), encoding="unicode")


def _session_key(answer: ET.Element, exchange_key: ec.EllipticCurvePrivateKey, engine_key: Ed25519PublicKey) -> bytes:
    """Derive the session key from the engine's half of the login, once ``engine_key`` has verified it."""
    try:
        public_value = base64.b64decode(answer.get("public_key", ""))
        engine_key.verify(base64.b64decode(answer.get("signature", "")), _signed_digest(public_value))
        peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public_value)
    except (InvalidSignature, ValueError) as exc:
        raise EngineUnverifiedError() from exc
    shared = exchange_key.exchange(ec.ECDH(), peer)
    return HKDF(algorithm=hashes.SHA256(), length=KEY_BYTES, salt=None, info=None).derive(shared)


@dataclass(frozen=True)
class Sealed:
    """One encrypted text and the nonce it was encrypted under, both base64 as the wire carries them."""

    text: str
    nonce: str


class SecureSession:
    """One login's session key, good for the connection it was made on."""

    def __init__(self, client: ControlClient, key: bytes, entropy: Entropy) -> None:
        """Hold ``client``, the connection logged in, and the ``key`` the login derived."""
        self.client = client
        self._cipher = ChaCha20Poly1305(key)
        self._entropy = entropy
        self._sent_nonces: set[bytes] = set()

    def seal(self, text: str) -> Sealed:
        """Encrypt ``text`` under a fresh nonce."""
        nonce = self._entropy.nonce()
        self._sent_nonces.add(nonce)
        return Sealed(_wire(self._cipher.encrypt(nonce, text.encode(), None)), _wire(nonce))

    def unseal(self, sealed: Sealed) -> str:
        """Decrypt text the engine sent, raising where it was altered or is not this session's."""
        try:
            nonce, text = base64.b64decode(sealed.nonce), base64.b64decode(sealed.text)
            plain = self._cipher.decrypt(nonce, text, None).decode()
        except (InvalidTag, ValueError) as exc:
            raise SealedTextUnreadableError() from exc
        # both directions share one key, so this session's own text decrypts too when someone sends it back
        if nonce in self._sent_nonces:
            raise SealedTextUnreadableError()
        return plain


async def authenticate(
    client: ControlClient,
    app: AppIdentity,
    *,
    engine_key: Ed25519PublicKey = HQPLAYER_KEY,
    entropy: Entropy | None = None,
) -> SecureSession:
    """Log ``app`` in over ``client``'s open connection and return the encrypted session.

    Raises the daemon's refusal of an app it does not know, and ``EngineUnverifiedError`` where the answer is not
    signed by ``engine_key``.
    """
    entropy = entropy or SystemEntropy()
    exchange_key = entropy.exchange_key()
    answer = await client.request_accepted(_login(app, exchange_key.public_key()))
    return SecureSession(client, _session_key(answer, exchange_key, engine_key), entropy)
