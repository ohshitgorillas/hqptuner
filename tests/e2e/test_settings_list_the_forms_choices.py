"""Backend, Rate conversion, Remodulator structure and PCM rate conversion list what HQPlayer's own form lists.

The HTTP fake serves HQPlayer's captured 6.2.1 `/config` form (the `real_form` fixture). Each setting's drawer, opened
in a real browser, offers exactly the choices that form's select holds, in the form's order, with the form's current
one picked. The expectation is read out of the captured form through its parser, never typed here.

Policy notes:

- Controls are found by wire identity: the rail stage (`data-stage`), the tab (`data-tab`), the row's catalog key
  (`data-k`, `data-list`), the option's value (`data-v`).
- Backend is a row of switch buttons carrying the form's option values; the other three are lists the row's plate
  opens, whose lines carry the form's option labels. What each shows is the pair of the option and whether it is picked.
- The page's "Option style" is Standard, the engine's own names in the form's order; Simplified regroups a list in the
  plain-names overlay's curated order by design, so the form's order is read in Standard.
- Not pinned: the lists of the other settings. The store-lane test covers them from the same served reading.
"""

import contextlib
from typing import Literal

import pytest
from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout
from realforms import config_form, real_config_html

from e2e.support import stack as stack_support

#: Ceiling on the UI reaching a condition already set in motion, in the milliseconds playwright takes.
SETTLE_MS = 15_000

#: The captured form every case reads.
RELEASE = "6.2.1"

#: What the page reads off one switch button or list line: the option's wire identity, and whether it is picked.
SWITCH_PICKED = """
  [...document.querySelectorAll('#drawer-output .drow[data-k="backend"] .seg button[data-v]')]
    .map((b) => [b.dataset.v, b.classList.contains('on')])
"""
LINE_PICKED = """
  [...document.querySelectorAll('.orow[data-v]')]
    .map((r) => [r.dataset.v, r.getAttribute('aria-selected') === 'true'])
"""

#: The browser-held "Option style" preference, and its Standard value.
OPTION_STYLE = "hqptuner.plainNames"
STANDARD = "0"


def _form_choices(name: str, *, by: Literal["value", "label"]) -> list[tuple[str, bool]]:
    """The select `name`'s options in the form's order, each by `value` or `label` and whether it is picked."""
    form = config_form(real_config_html(RELEASE))
    select = next(field for field in form["fields"] if field["name"] == name)
    return [(option[by], option["selected"]) for option in select["options"]]


def _open_stage(page: Page, stack: stack_support.Stack, stage: str, tab: str) -> None:
    """Load the page in Standard option style, open `stage`'s drawer from the rail and switch to its `tab`."""
    page.add_init_script(f"window.localStorage.setItem('{OPTION_STYLE}', '{STANDARD}')")
    page.goto(f"{stack.base_url}/")
    page.locator(f'nav.rail button[data-stage="{stage}"]').click(timeout=SETTLE_MS)
    page.locator(f'#drawer-{stage} [role="tab"][data-tab="{tab}"]').click(timeout=SETTLE_MS)


def _rows(page: Page, first: Locator, script: str) -> list[tuple[str, bool]]:
    """Once `first` is on the page, or the settle ceiling has passed, every option the page offers as a (wire identity,
    picked) pair, in its order: a page that offers none reads as an empty list, not as a timeout."""
    with contextlib.suppress(PlaywrightTimeout):
        first.wait_for(state="visible", timeout=SETTLE_MS)
    return [(value, picked) for value, picked in page.evaluate(script)]


@pytest.mark.usefixtures("real_form")
def test_backend_switch_offers_the_forms_backends(page: Page, stack: stack_support.Stack) -> None:
    """Backend's switch has one button for each backend the form lists, the form's current one lit."""
    _open_stage(page, stack, "output", "device")
    first = page.locator('#drawer-output .drow[data-k="backend"] .seg button[data-v]').first
    assert _rows(page, first, SWITCH_PICKED) == _form_choices("backend", by="value")


@pytest.mark.usefixtures("real_form")
@pytest.mark.parametrize(
    ("where", "key", "field"),
    [
        (("resampling", "sdm"), "sdm_conversion", "sdm_conversion"),
        (("dsd", "sdm"), "sdm_integrator", "integrator"),
        (("dsd", "pcm"), "pcm_conversion", "pcm_conversion"),
    ],
)
def test_conversion_list_offers_the_forms_choices(
    page: Page, stack: stack_support.Stack, where: tuple[str, str], key: str, field: str
) -> None:
    """The list a conversion setting's plate opens has one line for each choice the form lists, the current picked."""
    stage, tab = where
    _open_stage(page, stack, stage, tab)
    page.locator(f'#drawer-{stage} button[data-list="{key}"]').click(timeout=SETTLE_MS)
    first = page.locator(".orow[data-v]").first
    assert _rows(page, first, LINE_PICKED) == _form_choices(field, by="label")
