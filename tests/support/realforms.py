"""HQPlayer's real forms, and every form a test builds from them, each distinct markup parsed once per run.

A case that reads a form takes a copy of the one parse, so what it does to the copy never reaches the next case.
"""

from copy import deepcopy
from functools import cache
from pathlib import Path

from hqptuner.conf.formparse import parse_config_form, parse_matrix_form
from hqptuner.conf.httpforms import ConfigForm, MatrixForm

FIXTURES = Path(__file__).parent / "fixtures"


@cache
def real_config_html(release: str) -> str:
    """Return the markup of the config form HQPlayer ``release`` serves."""
    return (FIXTURES / f"config-form-{release}.html").read_text()


@cache
def real_matrix_html(release: str) -> str:
    """Return the markup of the matrix form HQPlayer ``release`` serves."""
    return (FIXTURES / f"matrix-{release}.html").read_text()


@cache
def _parsed_config(html: str) -> ConfigForm:
    return parse_config_form(html)


@cache
def _parsed_matrix(html: str) -> MatrixForm:
    return parse_matrix_form(html)


def config_form(html: str) -> ConfigForm:
    """Return the parsed config form of ``html``, parsing each distinct markup once."""
    return deepcopy(_parsed_config(html))


def matrix_form(html: str) -> MatrixForm:
    """Return the parsed matrix form of ``html``, parsing each distinct markup once."""
    return deepcopy(_parsed_matrix(html))
