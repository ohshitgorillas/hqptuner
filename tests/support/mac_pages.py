"""The Mac ``/config`` pages a test writes out: the captured one with another profile list or other devices."""

from fake_mac_http import CONFIG_PAGE
from mac_devices import TEAMS, Device

#: The profile the captured page lists.
CAPTURED = '<option value="fart">fart</option>\n'


def options(*names: str) -> str:
    """One list option per name, each its own value."""
    return "".join(f'<option value="{name}">{name}</option>\n' for name in names)


def listing(*names: str, page: str = CONFIG_PAGE) -> str:
    """``page`` with these profiles in HQPlayer's own list, the unnamed default apart."""
    return page.replace(CAPTURED, options(*names))


def with_devices(*added: str) -> str:
    """The captured page with these ``coreaudio`` device options ahead of its own."""
    return CONFIG_PAGE.replace('<option value="110">', "".join(added) + '<option value="110">')


def with_net_device(option: str) -> str:
    """The captured page once a network device is found, listed as ``option``."""
    return CONFIG_PAGE.replace('<select name="net_device">', f'<select name="net_device">{option}')


def without_device(device: Device) -> str:
    """The captured page once ``device`` is gone from its list."""
    return CONFIG_PAGE.replace(f'<option value="{device[0]}">{device[1]}</option>', "")


#: The profile list read by read while HQPlayer's entry for ``Lounge`` is replaced: deleted, then saved again.
RELISTED = [listing(), listing("Lounge")]
#: The captured page once the device it lists as 69 is gone.
PAGE_WITHOUT_69 = without_device(TEAMS)
