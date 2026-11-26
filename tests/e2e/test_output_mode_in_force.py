"""The Output mode row shows the mode in force, and stages only a change of it.

The control fake reports SDM in force. In the Output drawer's Format tab the Mode row lists the modes by the Engine's
own index, so the lit button is the index the engine reports. A pick of the mode already in force leaves nothing to
apply, and a pick of the other one stages one change, as the app's own staged buffer holds it.

Policy notes:

- Controls are found by wire identity: the drawer, its tab, the row's catalog key and the option's `data-v`, which is
  the Engine's index of the mode.
- A mode already in force is picked by going away to the other mode and back, since the lit button takes no tap.
- The staged mode is the live bucket's `mode` entry, flattened here to `mode.value`.
- Not pinned: the apply report beyond its refusal code; the REST lane covers it.
"""

import contextlib
from collections.abc import Callable, Iterator

import pytest
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from e2e.support import stack as stack_support

#: Ceiling on the UI or the engine reaching a condition already set in motion, in the milliseconds playwright takes.
SETTLE_MS = 15_000

#: The Engine's list index of each output mode, as the control fake carries and reports it in State.
PCM = "1"
SDM = "2"

#: The Mode row on the Output drawer.
MODE_ROW = '#drawer-output .drow[data-k="output_mode"]'

#: A row with an edit staged against it.
DIRTY = "[data-dirty]"

#: The staged buffer's entry for a pick of PCM, and the refusal code of an apply with nothing staged.
STAGED_PCM = {"mode.value": PCM}
NOTHING_STAGED = "nothing_staged"


@pytest.fixture
def sdm_in_force(stack: stack_support.Stack) -> Iterator[None]:
    """The control fake's engine on SDM for this case, on whatever it ran before after it."""
    before = stack.control_state["mode"]
    stack.control_state["mode"] = SDM
    yield
    stack.control_state["mode"] = before


def _open_mode_row(page: Page, stack: stack_support.Stack) -> None:
    """Load the page, open the Output drawer's Format tab and wait for the Mode row to show a mode lit."""
    page.goto(f"{stack.base_url}/")
    page.locator('nav.rail button[data-stage="output"]').click(timeout=SETTLE_MS)
    page.locator('#drawer-output [role="tab"][data-tab="format"]').click(timeout=SETTLE_MS)
    with contextlib.suppress(PlaywrightTimeout):
        page.locator(f"{MODE_ROW} .seg button.on").wait_for(state="visible", timeout=SETTLE_MS)


def _lit(page: Page) -> str | None:
    """The mode the row shows lit, by its index, None while none is."""
    lit = page.evaluate(f"document.querySelector('{MODE_ROW} .seg button.on')?.dataset.v ?? null")
    return lit if isinstance(lit, str) else None


def _pick(page: Page, mode: str) -> None:
    """Tap `mode` on the Mode row; with no such button nothing is tapped, and the case's assertion judges that."""
    with contextlib.suppress(PlaywrightTimeout):
        page.locator(f'{MODE_ROW} .seg button[data-v="{mode}"]').click(timeout=SETTLE_MS)


def _settled(page: Page, *, edited: bool) -> None:
    """Wait for the Mode row to show an edit against it (or none), so a read of the buffer follows the pick.

    A row that never gets there is read as it stands: the case's own assertion judges it."""
    row = f"{MODE_ROW}{DIRTY}" if edited else f"{MODE_ROW}:not({DIRTY})"
    with contextlib.suppress(PlaywrightTimeout):
        page.locator(row).wait_for(state="attached", timeout=SETTLE_MS)


def _apply_refusal(page: Page, stack: stack_support.Stack) -> str | None:
    """The code the app refuses an apply with, None when it does not refuse."""
    code = page.request.post(f"{stack.base_url}/api/config/apply", data={}).json().get("code")
    return code if isinstance(code, str) else None


@pytest.mark.usefixtures("sdm_in_force")
def test_the_mode_row_shows_the_mode_in_force_picked(page: Page, stack: stack_support.Stack) -> None:
    """With SDM in force, SDM is the lit button on the Mode row."""
    _open_mode_row(page, stack)
    assert _lit(page) == SDM


@pytest.mark.usefixtures("sdm_in_force")
def test_picking_the_mode_in_force_leaves_nothing_to_apply(
    page: Page, stack: stack_support.Stack, staged_changes: Callable[[], dict[str, str]]
) -> None:
    """PCM staged and SDM picked back, the buffer is empty again and an apply is refused for having nothing staged."""
    _open_mode_row(page, stack)
    _pick(page, PCM)
    _settled(page, edited=True)
    away = staged_changes()
    _pick(page, SDM)
    _settled(page, edited=False)
    assert (away, staged_changes(), _apply_refusal(page, stack)) == (STAGED_PCM, {}, NOTHING_STAGED)


@pytest.mark.usefixtures("sdm_in_force")
def test_picking_the_other_mode_stages_one_change(
    page: Page, stack: stack_support.Stack, staged_changes: Callable[[], dict[str, str]]
) -> None:
    """With SDM in force, picking PCM stages that one change."""
    _open_mode_row(page, stack)
    _pick(page, PCM)
    _settled(page, edited=True)
    assert staged_changes() == STAGED_PCM
