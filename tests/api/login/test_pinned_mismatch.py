"""Which of the values a login or save names differ from the ones the environment pins.

The refusal names the address alone, the credentials alone, or all of them, so the decision is which group differs:
the host is the address, and a username or password that differs is the credentials. Every case pins all three fields
to the same values and varies what the caller typed, so the answer depends only on which typed values differ.
"""

import pytest

from hqptuner.core.connection import PinnedMismatch, pinned_host, pinned_mismatch

PINNED = {"HQPTUNER_HQP_HOST": "127.0.0.1", "HQPTUNER_HQP_USERNAME": "admin", "HQPTUNER_HQP_PASSWORD": "pw"}


@pytest.mark.parametrize(
    ("host", "username", "password", "expected"),
    [
        ("127.0.0.1", "admin", "pw", PinnedMismatch.NONE),
        ("192.0.2.7", "admin", "pw", PinnedMismatch.ADDRESS),
        ("127.0.0.1", "other", "pw", PinnedMismatch.CREDENTIALS),
        ("127.0.0.1", "admin", "other", PinnedMismatch.CREDENTIALS),
        ("192.0.2.7", "admin", "other", PinnedMismatch.ALL),
    ],
    ids=["none-differs", "host-differs", "username-differs", "password-differs", "host-and-password-differ"],
)
def test_the_mismatch_names_the_group_of_pinned_values_the_caller_typed_differently(
    monkeypatch: pytest.MonkeyPatch, host: str, username: str, password: str, expected: PinnedMismatch
) -> None:
    for name, value in PINNED.items():
        monkeypatch.setenv(name, value)
    assert pinned_mismatch(host, username, password) is expected


def test_a_value_the_environment_does_not_pin_never_mismatches(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in PINNED:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HQPTUNER_HQP_PASSWORD", "pw")
    assert pinned_mismatch("192.0.2.7", "other", "pw") is PinnedMismatch.NONE


@pytest.mark.parametrize(
    ("variable", "expected"),
    [("192.0.2.7", "192.0.2.7"), (None, None), ("  ", None)],
    ids=["pinned", "unset", "blank"],
)
def test_the_pinned_host_is_the_non_empty_value_of_the_host_variable(
    monkeypatch: pytest.MonkeyPatch, variable: str | None, expected: str | None
) -> None:
    monkeypatch.delenv("HQPTUNER_HQP_HOST", raising=False)
    if variable is not None:
        monkeypatch.setenv("HQPTUNER_HQP_HOST", variable)
    assert pinned_host() == expected
