"""Browser end-to-end pin on the closed HF filter select under the Simplified option style.

With the engine on HQPlayer 6.3's HF filter list and Option style Simplified, the
closed HF filter select on the Output tab names an engaged `20k mp` in the
overlay's words, in full. The store suite pins the words and the `plain` width
class; only a real browser lays the label out, so only here can a clipped or
wrapped label be seen.

The stack is this module's own, seeded on the control fake's 6.3 list before the
app starts: the app reads the enumerations at startup, and the session stack
serves the 6.2 list. The expected words are read from the shipped overlay rather
than written here, since they are the owner's copy (docs/testing.md rule 9).

Policy notes (docs/testing.md): one plain `assert` per test; locators and bounded
waits do the waiting; the tab is found by `data-testid` and the field by `data-k`.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, ViewportSize

from e2e.support import stack as stack_support
from hqptuner.api.gate import LOGIN_COOKIE

#: Ceiling on the SPA's first paint and on the label settling: a bound on a
#: condition poll, never a duration anything is expected to take.
LOAD_MS = 30_000

#: The narrowest desktop width the closed select is held to.
VIEWPORT: ViewportSize = {"width": 1280, "height": 800}

#: The HF filter field's schema key, rendered in `data-k`.
HF_KEY = "junk_filter"

#: `20k mp`, the longest overlay label, by its position in the fake's 6.3 list,
#: which is what `State.filter_junk` reports.
ENGAGED = "4"

#: The engaged filter's engine name, the overlay's key for it.
ENGAGED_NAME = "20k mp"

#: The localStorage key and value of the Simplified option style.
SIMPLIFIED = ("hqptuner.plainNames", "1")

OVERLAY = Path(__file__).resolve().parents[2] / "hqptuner" / "data" / "junk-filter-plain-names.json"

#: Whether the closed select's label sits on one line inside the box's content edge.
FITS = """(box) => {
  const range = document.createRange();
  range.selectNodeContents(box);
  const lines = range.getClientRects();
  const text = range.getBoundingClientRect();
  const edge = box.getBoundingClientRect().right - parseFloat(getComputedStyle(box).paddingRight);
  return lines.length === 1 && text.right <= edge;
}"""


@pytest.fixture(scope="module")
def stack_63(tmp_path_factory: pytest.TempPathFactory) -> Iterator[stack_support.Stack]:
    """A stack whose control fake serves the 6.3 HF list with `20k mp` engaged."""
    yield from stack_support.stack(
        tmp_path_factory.mktemp("e2e-hf63"), seed={"_junk_build": "6.3", "filter_junk": ENGAGED}
    )


@pytest.fixture
def page_63(browser: Browser, stack_63: stack_support.Stack) -> Iterator[Page]:
    """A logged-in page on that stack at 1280 px, with Simplified set before the app boots."""
    context = browser.new_context(viewport=VIEWPORT)
    context.add_cookies(
        [
            {
                "name": LOGIN_COOKIE,
                "value": stack_63.login,
                "url": stack_63.base_url,
                "httpOnly": True,
                "sameSite": "Strict",
            }
        ]
    )
    context.add_init_script(f"localStorage.setItem({json.dumps(SIMPLIFIED[0])}, {json.dumps(SIMPLIFIED[1])});")
    try:
        yield context.new_page()
    finally:
        context.close()


def test_the_closed_hf_select_shows_the_longest_overlay_label_in_full(
    page_63: Page, stack_63: stack_support.Stack
) -> None:
    """At 1280 px in Simplified, an engaged `20k mp` reads in the overlay's words on one line inside the box."""
    words = json.loads(OVERLAY.read_text())[HF_KEY][ENGAGED_NAME]["short"]
    page_63.goto(stack_63.base_url)
    page_63.click("[data-testid='tab-output']", timeout=LOAD_MS)
    box = page_63.locator(f".field[data-k='{HF_KEY}'] button.dd-box")
    page_63.wait_for_function(
        "([sel, want]) => document.querySelector(sel)?.textContent.trim() === want",
        arg=[f".field[data-k='{HF_KEY}'] button.dd-box", words],
        timeout=LOAD_MS,
    )
    assert box.evaluate(FITS)
