"""Logging in to HQPlayer over 4321: what the app sends, and whose answer it accepts.

Expected values are Botan's, the library HQPlayer's published client uses, never this code's own output.
"""

import pytest
from fake_secure import ACCEPTED_LOGIN, APP, ENGINE_KEY, KEYS, LOGIN, TEXTS, secure_fake

from hqptuner.engine.controlerrors import CommandRefusedError
from hqptuner.engine.secure.sessionauth import EngineUnverifiedError, Sealed, SealedTextUnreadableError, authenticate


@pytest.mark.parametrize(
    ("attribute", "expected"),
    [
        ("client_id", APP.app_id),
        ("public_key", KEYS["client_public"]),
        ("signature", KEYS["client_signature"]),
    ],
)
async def test_the_login_carries_the_app_id_and_its_signed_temporary_key(attribute: str, expected: str) -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        await fake.login()
    assert [login.get(attribute) for login in fake.sent(LOGIN)] == [expected]


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(
            f'<{LOGIN} public_key="{KEYS["engine_public"]}" signature="{KEYS["client_signature"]}"/>',
            id="signed by another key",
        ),
        pytest.param(
            f'<{LOGIN} public_key="{KEYS["client_public"]}" signature="{KEYS["engine_signature"]}"/>',
            id="signature of another value",
        ),
        pytest.param(f'<{LOGIN} public_key="{KEYS["engine_public"]}"/>', id="unsigned"),
        pytest.param(f'<{LOGIN} public_key="{KEYS["engine_public"]}" signature="A"/>', id="signature not base64"),
    ],
)
async def test_an_engine_that_does_not_prove_its_key_gets_no_session(answer: str) -> None:
    async with secure_fake({LOGIN: answer}) as fake:
        with pytest.raises(EngineUnverifiedError):
            await fake.login()


async def test_an_app_hqplayer_does_not_know_is_reported_as_its_refusal() -> None:
    async with secure_fake({LOGIN: f'<{LOGIN} result="Error">no info</{LOGIN}>'}) as fake:
        with pytest.raises(CommandRefusedError, match="no info"):
            await fake.login()


async def test_text_the_engine_encrypted_is_read_back() -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        session = await fake.login()
    document = TEXTS["document"]
    assert session.unseal(Sealed(document.sealed, document.nonce)) == document.plain


@pytest.mark.parametrize(
    "sealed",
    [
        pytest.param(Sealed(TEXTS["document"].sealed, TEXTS["name"].nonce), id="another message's nonce"),
        pytest.param(Sealed("A" + TEXTS["document"].sealed[1:], TEXTS["document"].nonce), id="altered text"),
        pytest.param(Sealed(TEXTS["document"].sealed, ""), id="no nonce"),
        pytest.param(Sealed("A", TEXTS["document"].nonce), id="text not base64"),
    ],
)
async def test_text_that_does_not_decrypt_is_an_error(sealed: Sealed) -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        session = await fake.login()
    with pytest.raises(SealedTextUnreadableError):
        session.unseal(sealed)


async def test_each_login_sends_a_temporary_key_of_its_own() -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        for _ in range(2):
            await authenticate(fake.client, APP, engine_key=ENGINE_KEY)
    assert len({login.get("public_key") for login in fake.sent(LOGIN)}) == 2


async def test_the_same_text_encrypted_twice_goes_out_under_two_nonces() -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        session = await authenticate(fake.client, APP, engine_key=ENGINE_KEY)
    assert session.seal("Living room").nonce != session.seal("Living room").nonce


async def test_text_the_app_encrypted_is_an_error_when_it_comes_back_as_the_engines() -> None:
    async with secure_fake({LOGIN: ACCEPTED_LOGIN}) as fake:
        session = await fake.login([TEXTS["document"]])
    sealed = session.seal(TEXTS["document"].plain)
    with pytest.raises(SealedTextUnreadableError):
        session.unseal(sealed)
