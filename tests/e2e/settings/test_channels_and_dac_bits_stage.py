"""Channels and DAC bits, changed in the Output drawer, stage real changes.

The HTTP fake serves HQPlayer's captured 6.2.1 `/config` form (the `real_form` fixture). In the Output drawer's Format
tab a user switches the channel layout and types into the number boxes; what is staged is read from the app's own
staged buffer, never from the page's copy.

Policy notes:

- Controls are found by wire identity: the drawer id, the tab (`data-tab`), the row's catalog key (`data-k`), the
  layout button's value (`data-v`, the layout's channel count, or `manual`).
- A case that needs the engine on another channel count puts it there the way any client does, through the app's own
  staging and apply on the restore lane, and the module puts it back at two once it is done. Each case starts from a
  buffer holding nothing: the autouse reset in `conftest` empties it.
- The backend in force is the fake's `network`, so DAC bits is the network group's row, `net_bits`, whose form entry
  reads 15 within 0 to 32.
- Not pinned: that the box turns a typed number into the nearest bound, which the JS store suite covers; here only its
  one visible outcome, a 64 typed beside a limit of 32 staging 32.
"""

import contextlib
import functools
from collections.abc import Callable, Iterator

import pytest
from playwright.sync_api import APIRequestContext, Browser, Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from e2e.support import stack as stack_support

#: Ceiling on the UI or the engine reaching a condition already set in motion, in the milliseconds playwright takes.
SETTLE_MS = 15_000

#: The same ceiling, in seconds, for a wait on the fake's own state.
SETTLE_S = SETTLE_MS / 1000

#: The channel count the fake starts at, which every case leaves it at.
DEFAULT_CHANNELS = "2"

#: A layout other than the default, as the channel count it names.
OTHER_LAYOUT = "6"

#: The restore row that lets the fake daemon adopt an uploaded config's channel count.
CHANNELS_ADOPTED = {"channels": ("engine", "channels")}

#: The Output drawer's Format tab rows by catalog key: the layout switch, and the network group's DAC bits.
CHANNELS_ROW = '#drawer-output .drow[data-k="channels"]'
BITS_ROW = '#drawer-output .drow[data-k="net_bits"]'

#: A row with an edit staged against it.
DIRTY = "[data-dirty]"

#: The DAC bits the form carries for the network backend.
FORM_BITS = "15"

#: The DAC bits limit the form gives, and a number beyond it.
BITS_LIMIT = "32"
BITS_BEYOND = "64"
BITS_INSIDE = "16"

#: A channel count typed into the Manual box, different from the one in force.
MANUAL_TYPED = "4"


def _put_channels(request: APIRequestContext, stack: stack_support.Stack, count: str) -> None:
    """Put the engine on `count` channels through the app's staging and apply, unless it is already there."""
    if stack.http_state["channels"] == count:
        return
    base = stack.base_url
    stack.http_state["_adopts"] = CHANNELS_ADOPTED
    request.post(f"{base}/api/config/stage", data={"http": {"channels": count}})
    request.post(f"{base}/api/config/apply", data={})
    with stack.http_state.condition:
        stack.http_state.condition.wait_for(lambda: stack.http_state["channels"] == count, timeout=SETTLE_S)


@pytest.fixture
def engine_channels(page: Page, stack: stack_support.Stack) -> Callable[[str], None]:
    """A call that puts the engine on a channel count through the app's staging and apply."""
    return functools.partial(_put_channels, page.request, stack)


@pytest.fixture(scope="module", autouse=True)
def _channels_back_at_default(browser: Browser, stack: stack_support.Stack) -> Iterator[None]:
    """Leave the engine at the default channel count once this module is done with it."""
    yield
    context = browser.new_context()
    try:
        _put_channels(context.request, stack, DEFAULT_CHANNELS)
    finally:
        context.close()
    stack.http_state["_adopts"] = {}


def _drawer(page: Page, stack: stack_support.Stack) -> None:
    """Load the page and open the Output drawer on its Format tab."""
    page.goto(f"{stack.base_url}/")
    page.locator('nav.rail button[data-stage="output"]').click(timeout=SETTLE_MS)
    page.locator('#drawer-output [role="tab"][data-tab="format"]').click(timeout=SETTLE_MS)


def _shown(locator: Locator) -> Locator:
    """`locator`, once it is visible or the settle ceiling has passed: a page that never shows it is for the case's
    own assertion to judge, not a timeout here."""
    with contextlib.suppress(PlaywrightTimeout):
        locator.wait_for(state="visible", timeout=SETTLE_MS)
    return locator


def _start_on(page: Page, stack: stack_support.Stack, layout: str) -> str | None:
    """Open the drawer, wait for the layout switch to show `layout` lit, and say which layout it shows lit."""
    _drawer(page, stack)
    _shown(page.locator(f'{CHANNELS_ROW} .seg button[data-v="{layout}"].on'))
    return _lit(page)


def _lit(page: Page) -> str | None:
    """The layout the switch shows lit, `manual` for Manual, None while none is."""
    lit = page.evaluate(f"document.querySelector('{CHANNELS_ROW} .seg button.on')?.dataset.v ?? null")
    return lit if isinstance(lit, str) else None


def _manual_box(page: Page) -> Locator:
    """The channel count's number box once it is enabled."""
    return _shown(page.locator(f'{CHANNELS_ROW} input[type="number"]:not([disabled])'))


def _bits_box(page: Page) -> Locator:
    """The network DAC bits number box."""
    return _shown(page.locator(f'{BITS_ROW} input[type="number"]'))


def _pick(page: Page, layout: str) -> None:
    """Tap `layout` on the layout switch."""
    page.locator(f'{CHANNELS_ROW} .seg button[data-v="{layout}"]').click(timeout=SETTLE_MS)


def _type_into(page: Page, box: Locator, value: str) -> str:
    """Type `value` into a number box and leave it, which is what commits it; the value the box held before."""
    before = box.input_value(timeout=SETTLE_MS)
    box.fill(value, timeout=SETTLE_MS)
    page.keyboard.press("Tab")
    return before


def _staged(page: Page, staged_changes: Callable[[], dict[str, str]], row: str | None = None) -> dict[str, str]:
    """What the app holds staged.

    With `row`, first waits for that row to show an edit against it, so the answer is read once the edit has landed; a
    row that never shows one reads as nothing waited for, and the answer says what is staged all the same.
    """
    if row is not None:
        with contextlib.suppress(PlaywrightTimeout):
            page.locator(f"{row}{DIRTY}").wait_for(state="attached", timeout=SETTLE_MS)
    return staged_changes()


@pytest.mark.usefixtures("real_form")
@pytest.mark.parametrize(
    "move",
    [(OTHER_LAYOUT, "2"), (DEFAULT_CHANNELS, "6"), (DEFAULT_CHANNELS, "8")],
)
def test_a_layout_picked_from_another_stages_its_channel_count(
    page: Page,
    stack: stack_support.Stack,
    engine_channels: Callable[[str], None],
    staged_changes: Callable[[], dict[str, str]],
    move: tuple[str, str],
) -> None:
    """Stereo, 5.1 or 7.1, picked from another layout that the switch shows lit, stages its channel count alone."""
    start, layout = move
    engine_channels(start)
    lit = _start_on(page, stack, start)
    _pick(page, layout)
    assert (lit, _staged(page, staged_changes, CHANNELS_ROW)) == (start, {"channels": layout})


@pytest.mark.usefixtures("real_form")
def test_manual_shows_the_channel_count_in_force_in_an_enabled_box(
    page: Page, stack: stack_support.Stack, engine_channels: Callable[[str], None]
) -> None:
    """Manual, picked from a layout, opens the number box holding that layout's channel count."""
    engine_channels(OTHER_LAYOUT)
    _start_on(page, stack, OTHER_LAYOUT)
    _pick(page, "manual")
    assert _manual_box(page).input_value(timeout=SETTLE_MS) == OTHER_LAYOUT


@pytest.mark.usefixtures("real_form")
def test_manual_picked_from_a_layout_stages_nothing(
    page: Page,
    stack: stack_support.Stack,
    engine_channels: Callable[[str], None],
    staged_changes: Callable[[], dict[str, str]],
) -> None:
    """Manual, picked from a layout, is lit on the switch while the staged buffer stays empty."""
    engine_channels(OTHER_LAYOUT)
    _start_on(page, stack, OTHER_LAYOUT)
    _pick(page, "manual")
    _manual_box(page)
    assert (_lit(page), _staged(page, staged_changes)) == ("manual", {})


@pytest.mark.usefixtures("real_form")
def test_a_channel_count_typed_into_the_manual_box_stages_it(
    page: Page,
    stack: stack_support.Stack,
    engine_channels: Callable[[str], None],
    staged_changes: Callable[[], dict[str, str]],
) -> None:
    """A different channel count typed over the one the Manual box holds stages that count alone."""
    engine_channels(OTHER_LAYOUT)
    _start_on(page, stack, OTHER_LAYOUT)
    _pick(page, "manual")
    before = _type_into(page, _manual_box(page), MANUAL_TYPED)
    assert (before, _staged(page, staged_changes, CHANNELS_ROW)) == (OTHER_LAYOUT, {"channels": MANUAL_TYPED})


@pytest.mark.usefixtures("real_form")
def test_dac_bits_shows_the_value_the_form_gives(page: Page, stack: stack_support.Stack) -> None:
    """The network DAC bits box holds the 15 the 6.2.1 form carries."""
    _drawer(page, stack)
    assert _bits_box(page).input_value(timeout=SETTLE_MS) == FORM_BITS


@pytest.mark.usefixtures("real_form")
def test_a_dac_bits_value_inside_the_limits_stages_that_value(
    page: Page, stack: stack_support.Stack, staged_changes: Callable[[], dict[str, str]]
) -> None:
    """A DAC bits value typed inside 0 to 32 over the form's own stages that value alone."""
    _drawer(page, stack)
    before = _type_into(page, _bits_box(page), BITS_INSIDE)
    assert (before, _staged(page, staged_changes, BITS_ROW)) == (FORM_BITS, {"net_bits": BITS_INSIDE})


@pytest.mark.usefixtures("real_form")
def test_a_dac_bits_value_beyond_the_limit_stages_the_limit(
    page: Page, stack: stack_support.Stack, staged_changes: Callable[[], dict[str, str]]
) -> None:
    """A 64 typed over the form's DAC bits stages one change, of 32, and no 64 is staged anywhere."""
    _drawer(page, stack)
    before = _type_into(page, _bits_box(page), BITS_BEYOND)
    assert (before, _staged(page, staged_changes, BITS_ROW)) == (FORM_BITS, {"net_bits": BITS_LIMIT})
