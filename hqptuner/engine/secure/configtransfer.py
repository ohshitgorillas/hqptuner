"""HQPlayer's whole configuration XML read and written over an encrypted Control API session.

Everything known about how the two commands are laid out is in this module. It is a guess until an HQPlayer release
carries them: ``value`` is the encrypted base name of a configuration, empty for the default one, with its ``nonce``;
the element's text is the encrypted document, with a nonce of its own in ``text_nonce``.
"""

import xml.etree.ElementTree as ET

from hqptuner.engine.secure.sessionauth import Sealed, SecureSession


def _command(element_name: str, name: Sealed, document: Sealed | None = None) -> str:
    """Build a command naming a configuration, and carrying its document when there is one to send."""
    element = ET.Element(element_name, {"value": name.text, "nonce": name.nonce})
    if document is not None:
        element.set("text_nonce", document.nonce)
        element.text = document.text
    return ET.tostring(element, encoding="unicode")


async def export_configuration(session: SecureSession, name: str) -> str:
    """Return the XML of the configuration saved as ``name``, or of the default one for an empty name."""
    answer = await session.client.request_accepted(_command("ConfigurationExport", session.seal(name)))
    return session.unseal(Sealed(answer.text or "", answer.get("text_nonce", "")))


async def import_configuration(session: SecureSession, name: str, document: str) -> None:
    """Send ``document`` to be saved as the configuration ``name``; naming the running configuration reloads it.

    An accepted import is not proof of the save: the caller confirms it by exporting the configuration back.
    """
    # the engine decrypts the name before the document, so they are encrypted in that order
    sealed_name = session.seal(name)
    sealed_document = session.seal(document)
    await session.client.request_accepted(_command("ConfigurationImport", sealed_name, sealed_document))
