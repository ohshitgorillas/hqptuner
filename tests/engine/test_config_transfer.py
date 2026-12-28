"""The whole configuration read and written over an encrypted session.

The ciphertexts are Botan's (``fake_secure``). The attribute names are HQPTuner's guess at commands no HQPlayer
release answers yet, so a release that lays them out differently changes this file and ``configtransfer`` together.
"""

import pytest
from fake_secure import ACCEPTED_LOGIN, LOGIN, TEXTS, Vector, secure_fake

from hqptuner.engine.controlerrors import CommandRefusedError
from hqptuner.engine.secure.configtransfer import export_configuration, import_configuration
from hqptuner.engine.secure.sessionauth import SealedTextUnreadableError

EXPORT = "ConfigurationExport"
IMPORT = "ConfigurationImport"

DOCUMENT = TEXTS["document"]
NAMES = [pytest.param(TEXTS["name"], id="a saved configuration"), pytest.param(TEXTS["empty_name"], id="the default")]


def exported(vector: Vector) -> str:
    """The engine's answer to an export, carrying this vector's ciphertext."""
    return f'<{EXPORT} text_nonce="{vector.nonce}">{vector.sealed}</{EXPORT}>'


@pytest.mark.parametrize("name", NAMES)
async def test_an_export_asks_for_the_configuration_by_its_encrypted_name(name: Vector) -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN, EXPORT: exported(DOCUMENT)}) as fake:
        await export_configuration(await fake.login([name]), name.plain)
    assert [sent.attrib for sent in fake.sent(EXPORT)] == [{"value": name.sealed, "nonce": name.nonce}]


@pytest.mark.parametrize("text", [DOCUMENT, TEXTS["name"]], ids=["document", "other text"])
async def test_an_export_returns_the_text_the_engine_encrypted(text: Vector) -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN, EXPORT: exported(text)}) as fake:
        document = await export_configuration(await fake.login([TEXTS["empty_name"]]), TEXTS["empty_name"].plain)
    assert document == text.plain


async def test_an_export_whose_text_was_altered_is_an_error() -> None:
    altered = DOCUMENT._replace(sealed="A" + DOCUMENT.sealed[1:])
    async with secure_fake({LOGIN: ACCEPTED_LOGIN, EXPORT: exported(altered)}) as fake:
        session = await fake.login([TEXTS["name"]])
        with pytest.raises(SealedTextUnreadableError):
            await export_configuration(session, TEXTS["name"].plain)


@pytest.mark.parametrize("name", NAMES)
async def test_an_import_encrypts_the_name_first_and_the_document_under_a_nonce_of_its_own(name: Vector) -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN, IMPORT: f'<{IMPORT} result="OK"/>'}) as fake:
        await import_configuration(await fake.login([name, DOCUMENT]), name.plain, DOCUMENT.plain)
    assert [(sent.attrib, sent.text) for sent in fake.sent(IMPORT)] == [
        ({"value": name.sealed, "nonce": name.nonce, "text_nonce": DOCUMENT.nonce}, DOCUMENT.sealed)
    ]


async def test_an_import_hqplayer_turns_down_is_reported_as_its_refusal() -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN, IMPORT: f'<{IMPORT} result="Error">disk full</{IMPORT}>'}) as fake:
        session = await fake.login([TEXTS["name"], DOCUMENT])
        with pytest.raises(CommandRefusedError, match="disk full"):
            await import_configuration(session, TEXTS["name"].plain, DOCUMENT.plain)
