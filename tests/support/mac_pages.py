"""The Mac ``/config`` pages a test writes out: the captured one with another profile list."""

from fake_mac_http import CONFIG_PAGE

#: The profile the captured page lists.
CAPTURED = '<option value="fart">fart</option>\n'


def listing(*names: str, page: str = CONFIG_PAGE) -> str:
    """``page`` with these profiles in HQPlayer's own list, the unnamed default apart."""
    return page.replace(CAPTURED, "".join(f'<option value="{name}">{name}</option>\n' for name in names))
