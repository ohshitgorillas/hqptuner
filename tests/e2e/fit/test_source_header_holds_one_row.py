"""The page's Source header is one row at every plate size, with every switch it carries whole.

The Source section's header line holds its title, the hairline, the inline switches for Range and Frequency span, the
Display trigger last, and, while the one row holds them, the switches for the Meters pick (where the Source meter is
slim), the Levels floor and the VU reference. Those meter switches move as one group: they sit on the header at a plate
width that holds them and in the Display popover at a narrower one, so the header never needs more than one row. At each
plate size the design system names (Expanded 1366x1024, Normal 1180x820, Compact 1133x744), at the sizes Auto stretches
the plate to between them (`fit.AUTO_SIZES`) and at a width one CSS px either side of the one where the group moves, the
header is one row: the title, the hairline, every switch and Display share a single line, no switch's label, unit or
option wraps to a second line, and nothing the header holds is cut off or runs past the plate.

Each case lays the plate out under Auto for a window exactly the size it measures, so the plate fills the window at a
scale of 1, with the engine's data in and no stream playing (the switches show with none). Where the meter switches sit
on a slim Source meter (Auto's Compact and Normal layouts) the Meters pick shows one meter's row at a time, so the case
measures the header under each pick, the Levels floor with Levels and the VU reference with VU; where the meter is full
both rows show at once and one case measures them; where the switches are in the popover the header holds Range and
Frequency span whatever the pick, and one case measures it.

Policy notes:

- Geometry exists only in a real layout engine, so this is the browser lane.
- The header holds the switches it should: the case reads which switches the header carries, by machine identity, so a
  header that lost one, or kept one it should have moved, does not pass by being narrower.
- One row is measured two ways: every item of the header lies within the header's own row, and the header is no taller
  than its tallest item; and every line of text in it (title, label, unit, option) sits on one line.
- Cut off is measured as `e2e.support.fit.hiddenPast` measures it, over the header and every box that clips it, the
  plate and the page.
- Controls are found by machine identity: the Source section (`data-stage`), the header's switches (`data-testid`) and
  the Meters option (`data-v`).
- Waits are bounded condition-polls: fonts loaded and every finite animation settled.
"""

import pytest
from playwright.sync_api import Page, ViewportSize

from e2e.support import fit
from e2e.support import stack as stack_support

#: The header's switches, by machine identity.
RANGE = "source-range"
SPAN = "source-span"
METERS = "source-meters"
FLOOR = "source-floor"
VU_REF = "source-vu"

#: The plate widths, CSS px, at which the meter switches move onto the header (slim meter, full meter), and Auto windows
#: one CSS px either side of each: the slim layout at 819 tall, the full layout at 916.
SLIM_HOLDS_FROM = 1268
FULL_HOLDS_FROM = 1356
BOUNDARIES = {
    "slim-holds": ViewportSize(width=SLIM_HOLDS_FROM, height=819),
    "slim-under": ViewportSize(width=SLIM_HOLDS_FROM - 1, height=819),
    "full-holds": ViewportSize(width=FULL_HOLDS_FROM, height=916),
    "full-under": ViewportSize(width=FULL_HOLDS_FROM - 1, height=916),
}

#: Every size measured.
SIZES = {**fit.SIZES, **BOUNDARIES}

#: The sizes whose Source meter is full: Expanded, and the Auto sizes laid out as it.
FULL_SIZES = {"expanded", "auto-expanded-narrowest", "full-holds", "full-under"}

#: The sizes whose header holds the meter switches: the plate at least as wide as the group needs.
HOLDING = {"expanded", "auto-compact-widest", "slim-holds", "full-holds"}

#: The Meters picks a slim section offers, as the store holds them.
LEVELS = "levels"
VU = "vu"


def _picks(size: str) -> tuple[str | None, ...]:
    """The Meters picks whose header differs at `size`: both where a slim meter's switches sit on it, else none."""
    return (LEVELS, VU) if size in HOLDING and size not in FULL_SIZES else (None,)


#: Each case: a size, and the Meters pick it measures under (none where the pick changes nothing).
CASES = [(size, pick) for size in SIZES for pick in _picks(size)]


def _carries(size: str, pick: str | None) -> list[str]:
    """What the header carries, left to right, at `size` under `pick`."""
    if size not in HOLDING:
        return [RANGE, SPAN]
    if size in FULL_SIZES:
        return [RANGE, SPAN, FLOOR, VU_REF]
    return [RANGE, SPAN, METERS, FLOOR if pick == LEVELS else VU_REF]


#: Settles the page, taps the Meters option `pick` when there is one, settles again, then returns the switches the
#: Source header carries (`carries`) and each way it is not one whole row (`broken`): an item outside the header's row,
#: a header taller than its tallest item, a line of text broken over two lines, and content cut off or run past a box
#: that clips it.
MEASURE_JS = "async ({ pick, skip, rounding, ceiling }) => {" + fit.PRELUDE_JS + """
  await settle(ceiling);
  const head = () => document.querySelector('section[data-stage="source"] .sh');
  if (pick !== null) {
    const option = head().querySelector(`[data-testid="source-meters"] [data-v="${pick}"]`);
    if (option === null) throw new Error("the Source header carries no Meters switch");
    option.click();
    await until(() => head().querySelector(`[data-testid="source-meters"] [data-v="${pick}"].on`) !== null,
      ceiling, "the Meters pick to light");
    await settle(ceiling);
  }
  const header = head();
  if (header === null) throw new Error("the Source section shows no header");
  const name = (el) => {
    const id = el.getAttribute("data-testid");
    return el.tagName.toLowerCase() + (el.classList.length > 0 ? "." + [...el.classList].join(".") : "")
      + (id === null ? "" : `[data-testid="${id}"]`);
  };
  const carries = [...header.querySelectorAll('[data-testid^="source-"]')].map((el) => el.getAttribute("data-testid"));
  const broken = [];
  const row = header.getBoundingClientRect();
  const items = [...header.children].filter((el) => el.getClientRects().length > 0);
  for (const el of items) {
    const r = el.getBoundingClientRect();
    if (r.top < row.top - rounding || r.bottom > row.bottom + rounding) {
      broken.push(`${name(el)} lies outside the header's row`);
    }
  }
  const tallest = Math.max(...items.map((el) => el.getBoundingClientRect().height));
  if (row.height > tallest + rounding) {
    broken.push(`the header is ${Math.round(row.height)}px tall, its tallest item ${Math.round(tallest)}px`);
  }
  for (const el of header.querySelectorAll(".t, .eng, .u, button")) {
    const texts = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const tops = [];
    for (let t = texts.nextNode(); t !== null; t = texts.nextNode()) {
      if (t.textContent.trim() === "") continue;
      const range = document.createRange();
      range.selectNodeContents(t);
      for (const r of range.getClientRects()) if (r.width > 0 && r.height > 0) tops.push([r.top, r.height]);
    }
    if (tops.length === 0) continue;
    const spread = Math.max(...tops.map(([top]) => top)) - Math.min(...tops.map(([top]) => top));
    if (spread > Math.min(...tops.map(([, height]) => height)) / 2) broken.push(`${name(el)} text runs over two lines`);
  }
  broken.push(...hiddenPast(header, skip, "the Source header", rounding).map((line) => `cut off: ${line}`));
  return { carries, broken };
}
"""


def _header(page: Page, stack: stack_support.Stack, size: str, pick: str | None) -> dict[str, list[str]]:
    """Lay the plate out at `size`, measure the Source header under Meters pick `pick`; what it carries and breaks."""
    fit.load_plate(page, stack, SIZES[size])
    measure = {"pick": pick, "skip": fit.EXEMPT, "rounding": fit.ROUNDING, "ceiling": fit.SETTLE_TIMEOUT}
    found = page.evaluate(MEASURE_JS, measure)
    return {key: [str(line) for line in found[key]] for key in ("carries", "broken")}


@pytest.mark.parametrize(("size", "pick"), CASES)
def test_the_source_header_holds_one_row_with_every_switch_whole(
    page: Page, stack: stack_support.Stack, size: str, pick: str | None
) -> None:
    """At this size under this Meters pick, the Source header carries its switches on one row and cuts none off."""
    assert _header(page, stack, size, pick) == {"carries": _carries(size, pick), "broken": []}
