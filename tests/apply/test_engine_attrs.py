"""Writing an engine attribute the daemon left out of the document.

hqplayerd omits an ``<engine>`` attribute entirely while it sits at its default
(hqplayerd-readme.txt §1.2), so an override routinely targets an attribute that
is not in the config XML at all. A writer that only substitutes existing values
drops those overrides on the floor and the apply reads as a no-op.

"Everything else is untouched" is pinned by
tests/apply/test_engine_apply.py::test_apply_engine_preserves_unrelated_attribute;
this file is about the insertion alone.
"""

import io
import zipfile
from typing import Any

import pytest
from defusedxml.ElementTree import fromstring as _fromstring

from hqptuner.conf import engineconf
from hqptuner.core.manager import ConnectionManager

_NO_AUTO_FAMILY = b'<hqplayerd><engine channels="2"/></hqplayerd>'


def _engine_attrs(xml: bytes) -> dict[str, str]:
    """The ``<engine>`` tag's attributes, by a real parse of the produced document."""
    return dict(next(iter(_fromstring(xml.decode()).iter("engine"))).attrib)


def test_an_attribute_the_document_omits_is_written_onto_the_engine_tag() -> None:
    written = engineconf.set_engine_attrs(_NO_AUTO_FAMILY, {"auto_family": "1"})
    assert _engine_attrs(written).get("auto_family") == "1"


async def test_lpcores_is_written_onto_the_engine_tag_of_the_restored_config(
    http_manager: ConnectionManager, http_daemon: dict[str, Any]
) -> None:
    await http_manager.applyops.apply_engine({"lpcores": "1"})
    with zipfile.ZipFile(io.BytesIO(http_daemon["_restore_bytes"])) as z:
        assert _engine_attrs(z.read("hqplayerd.xml")).get("lpcores") == "1"


@pytest.mark.parametrize("value", ["2", "auto", ""])
def test_lpcores_outside_its_domain_is_refused_by_that_domain(value: str) -> None:
    with pytest.raises(engineconf.AttributeValueNotInDomainError):
        engineconf.validate_overrides({"lpcores": value})


@pytest.mark.parametrize(
    ("xml", "read"),
    [
        (b'<hqplayerd><engine ecores="pool" lpcores="1"/></hqplayerd>', {"ecores": "pool", "lpcores": "1"}),
        (b'<hqplayerd><engine ecores="pool"/></hqplayerd>', {"ecores": "pool"}),
    ],
    ids=["carried", "left out"],
)
def test_lpcores_reads_back_only_where_the_config_carries_it(xml: bytes, read: dict[str, str]) -> None:
    assert engineconf.read_engine_attrs(xml) == read
