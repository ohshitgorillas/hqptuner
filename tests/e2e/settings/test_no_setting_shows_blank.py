"""Every setting a drawer shows carries a value.

The HTTP fake serves HQPlayer's captured 6.2.1 `/config` form (the `real_form` fixture). Each drawer the rail opens,
on each of its tabs, is read in a real browser: every setting row on show must hold a value in its control.

Policy notes:

- Controls are found by wire identity and state: the rail stage (`data-stage`), the tab (`data-tab`), the open
  drawer (no `data-closed`), the row's catalog key (`data-k`), and what each control kind carries when it holds a
  value: a lit switch button (`on`), an input's or select's value, the text a list plate or the device picker shows,
  a slider's `aria-valuenow`.
- No value's wording is asserted, only that one is there. A row whose control is none of those kinds counts as
  blank, so a new kind of control gets a reader here before it can pass.
- A row a drawer does not put on show (a group folded away by its own switch) is not read.
- Not pinned: which rows a drawer holds, and what each value is. The lists, Channels, DAC bits and Output mode tests
  cover values against the form.
"""

import contextlib

import pytest
from playwright.sync_api import Page
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from e2e.support import stack as stack_support

#: Ceiling on the UI reaching a condition already set in motion, in the milliseconds playwright takes.
SETTLE_MS = 15_000

#: The rail's stages, in the page's order.
STAGES = "els => els.map((el) => el.dataset.stage)"

#: One drawer's tabs, in the page's order.
TABS = "els => els.map((el) => el.dataset.tab)"

#: Reads one open drawer: how many setting rows are on show, and the catalog key (or position) and control kind of
#: each row that shows no value.
READ = """
(drawer) => {
  const filled = {
    switch: (row) => {
      const buttons = [...row.querySelectorAll('.seg button[data-v]')];
      return buttons.length ? [buttons.some((b) => b.classList.contains('on'))] : [];
    },
    input: (row) => [...row.querySelectorAll('input:not([type="checkbox"])')].map((el) => el.value !== ''),
    select: (row) => [...row.querySelectorAll('select')].map(
      (el) => el.selectedIndex >= 0 && el.options[el.selectedIndex].text.trim() !== ''),
    plate: (row) => [...row.querySelectorAll('button[data-list]')].map((el) => el.innerText.trim() !== ''),
    device: (row) => [...row.querySelectorAll('.devpick .devbtn')].map((el) => el.innerText.trim() !== ''),
    slider: (row) => [...row.querySelectorAll('[role="slider"]')].map(
      (el) => (el.getAttribute('aria-valuenow') ?? '') !== ''),
  };
  const rows = [...document.querySelectorAll(`${drawer} .drow`)].filter((row) => row.offsetParent !== null);
  const blank = [];
  rows.forEach((row, at) => {
    const read = Object.entries(filled).flatMap(([kind, of]) => of(row).map((ok) => [kind, ok]));
    const name = row.dataset.k ?? `row ${at}`;
    if (!read.length) blank.push([name, 'unread']);
    read.filter(([, ok]) => !ok).forEach(([kind]) => blank.push([name, kind]));
  });
  return [rows.length, blank];
}
"""

#: True once no row on show in the open drawer is blank; a view with no setting rows is settled at once.
SETTLED = f"(drawer) => ({READ})(drawer)[1].length === 0"

#: True once the page has drawn a served reading into any drawer: some switch is lit.
SERVED = "() => document.querySelector('.drow .seg button.on') !== null"


def _open(stage: str) -> str:
    """The selector of `stage`'s drawer while it is the open one (`data-closed` marks every other drawer)."""
    return f"#drawer-{stage}:not([data-closed])"


def _views(page: Page) -> list[tuple[str, str | None]]:
    """Open each stage's drawer from the rail in turn and name every (stage, tab) view it offers; a drawer without
    tabs is one view."""
    views: list[tuple[str, str | None]] = []
    rail = page.locator("nav.rail button[data-stage]:not([hidden])")
    rail.first.wait_for(state="visible", timeout=SETTLE_MS)
    for stage in rail.evaluate_all(STAGES):
        page.locator(f'nav.rail button[data-stage="{stage}"]').click(timeout=SETTLE_MS)
        page.locator(_open(stage)).wait_for(state="visible", timeout=SETTLE_MS)
        tabs = page.locator(f'{_open(stage)} [role="tab"][data-tab]').evaluate_all(TABS)
        views.extend((stage, tab) for tab in tabs or [None])
    return views


def _read(page: Page, stage: str, tab: str | None) -> tuple[int, list[tuple[str, str]]]:
    """Show one view, opening its drawer from the rail unless it is already open, and read it once its rows hold
    values or the settle ceiling has passed: the rows on show and each blank one, so a view that never fills reads as
    its blanks, not as a timeout."""
    if page.locator(_open(stage)).count() == 0:
        page.locator(f'nav.rail button[data-stage="{stage}"]').click(timeout=SETTLE_MS)
    if tab is not None:
        page.locator(f'{_open(stage)} [role="tab"][data-tab="{tab}"]').click(timeout=SETTLE_MS)
    with contextlib.suppress(PlaywrightTimeout):
        page.wait_for_function(SETTLED, arg=_open(stage), timeout=SETTLE_MS)
    rows, blank = page.evaluate(READ, _open(stage))
    return rows, [(name, kind) for name, kind in blank]


@pytest.mark.usefixtures("real_form")
def test_every_setting_on_show_holds_a_value(page: Page, stack: stack_support.Stack) -> None:
    """Across every drawer and tab, once the page has drawn what the server read, some rows are on show and none of
    them is blank."""
    page.goto(f"{stack.base_url}/")
    views = _views(page)
    with contextlib.suppress(PlaywrightTimeout):
        page.wait_for_function(SERVED, timeout=SETTLE_MS)
    read = {view: _read(page, *view) for view in views}
    shown = sum(rows for rows, _ in read.values())
    blank = {view: gaps for view, (_, gaps) in read.items() if gaps}
    assert (shown > 0, blank) == (True, {})
