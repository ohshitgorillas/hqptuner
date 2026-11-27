"""Fixtures for the browser end-to-end suite.

Every test in this package drives a real headless chromium against a real,
running HQPTuner: the shipped app in its own subprocess, wired to the same wire
fakes the offline suite uses. Nothing inside the app is stubbed, so what these
tests assert on is the frontend, the REST API and the lanes together.

The whole package is skipped if `playwright` is not installed. The `e2e` marker
is applied to every test here automatically — do not write `pytestmark`.

Fixture API
===========

`stack` — session-scoped, yields a `Stack`
------------------------------------------

The running system. One per test session; it is expensive, so it is never torn
down between tests. Attributes:

- `stack.base_url` — `str`. Origin of the app under test, e.g.
  `"http://127.0.0.1:41213"`. No trailing slash. The SPA is at `base_url + "/"`
  and the REST API under `base_url + "/api/..."`.
- `stack.control_log` — `list[tuple[str, dict[str, str]]]`. Every control-API
  (port 4321) command the app has sent, in order, as `(command_name, attrs)` —
  e.g. `("SetFilter", {"value": "40"})`. Appended to live: read it after an
  action to assert what the app told the engine. It is *cumulative across the
  whole session*, so a test that cares about "what did this click send" should
  record `len(stack.control_log)` first and slice from there, or scan for its
  own command name rather than asserting on the list as a whole.
- `stack.control_state` — `dict[str, str]`. The control fake's live State,
  shared across connections the way a real daemon has one engine. Keys are the
  State attribute names (`"state"`, `"mode"`, `"rate"`, `"filter1x"`,
  `"filterNx"`, `"shaper"`, `"volume"`, ...; underscore-prefixed keys are the
  fake's own knobs). Reading it shows what a write actually applied; writing to
  it moves the engine with no command sent, which is how a test simulates the
  daemon changing underneath the UI. It starts at `fake_control.DEFAULTS`.
- `stack.http_state` — `dict[str, Any]`. The HTTP config fake's live state, as
  returned by `fake_http.state()` (`"title"`, `"backend"`, `"filter"`,
  `"samplerate"`, `"volume_fixed"`, `"_restore_attempts"`, ...) plus `"_port"`.
  This is the file-lane truth: an apply that goes through `/restore` shows up
  here.

Because the stack is session-scoped, state a test changes persists into the
next test. Tests must not assume a pristine engine; assert on the transition
they caused, not on absolute starting values.

The exception is the server's own mutable state, which `clean_slate` puts back
to where the session started before every test: the staged-edit buffer and any
preset a test saved. That state reaches the browser through fetches the app
makes AFTER its first render, so a test that inherits it cannot ask "is anything
staged" of a freshly loaded page without racing the answer — the leak surfaces as a helper timing out, not as an
assertion failing. Anything else server-side a new test learns to mutate belongs
in that fixture too.

`real_form` — module-scoped, yields nothing
--------------------------------------------
Name it in a test's arguments (or `usefixtures`) to have the HTTP fake serve HQPlayer's own 6.2.1 `/config` form,
read from `tests/support/fixtures/config-form-6.2.1.html`, instead of its small hand-made one, and the 6.2.1 `/matrix`
page captured with it. The form's `backend` and
`channels` follow `stack.http_state`; the rest is as HQPlayer served it. The default form returns after the module.

`staged_changes` — function-scoped, yields a call
-------------------------------------------------
Reads the staged buffer through the app (`GET /api/config/pending`), flattened to one value per setting name: a
restore-lane setting under its name, a live-lane one as `<key>.<arg>`.

`browser` — module-scoped, yields `playwright.sync_api.Browser`
----------------------------------------------------------------

Headless chromium, one per test module. Uses the binary named by the
`HQPTUNER_CHROMIUM` environment variable when set, otherwise playwright's own.
Tests rarely need it directly — take `page` instead.

`page` — function-scoped, yields `playwright.sync_api.Page`
------------------------------------------------------------

A fresh browser context and a fresh page for each test, both closed at
teardown, so cookies, storage and console state never leak between tests. The
page starts blank: navigate with `page.goto(stack.base_url)`.

Typical use
-----------

    def test_something(page, stack):
        page.goto(stack.base_url)
        page.locator("[data-testid='apply']").click()
        assert any(name == "SetFilter" for name, _ in stack.control_log)

Controls are addressed by machine identity: `data-testid` on the shell chrome,
`data-k` on every field wrapper, `data-v` on every option row.
"""

import functools
import http.client
import json
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api", reason="playwright is required for the browser e2e suite")

from chromium import launch
from playwright.sync_api import Browser, Page, sync_playwright

from e2e.support import stack as stack_support

HERE = Path(__file__).parent

#: pytest finds the hook below by name, never by reference; naming it here is
#: what tells a static dead-code sweep it is live.
__all__ = [
    "browser",
    "clean_slate",
    "page",
    "pytest_collection_modifyitems",
    "real_form",
    "session_archive",
    "session_start",
    "stack",
    "staged_changes",
]

#: The HQPlayer release whose captured `/config` form `real_form` has the HTTP fake serve.
REAL_FORM_RELEASE = "6.2.1"

#: How many reads of `/config` the app makes behind a switch of the form before it has taken the new one in.
FORM_READS_AFTER_SWITCH = 3

#: Ceiling on the app reading a changed `/config` form on its next poll.
FORM_SWITCH_TIMEOUT = 15.0

#: Ceiling on one reset call. Generous — the app is on loopback and answering
#: already, so a reset that takes this long is a hang worth failing on.
RESET_TIMEOUT = 10.0

#: The form field `POST /api/state-import` takes the archive under, and the file
#: name the reset uploads it as.
STATE_FIELD = "statefile"
STATE_FILENAME = "e2e-session-start-state.zip"

#: The multipart boundary around that upload: a run of characters a zip of the
#: stores does not carry.
STATE_BOUNDARY = "e2e-clean-slate-7f3a9c41d2b8"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark everything under tests/e2e/ `e2e`, so no author has to remember to."""
    for item in items:
        if item.path is not None and item.path.is_relative_to(HERE):
            item.add_marker("e2e")


@pytest.fixture(scope="session")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[stack_support.Stack]:
    """The app and its three fakes, up for the whole session."""
    yield from stack_support.stack(tmp_path_factory.mktemp("e2e"))


def _call(url: str, method: str, payload: dict[str, object] | None = None) -> object:
    """Send one JSON call to the running stack and return the decoded body, or None for an empty one."""
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"} if data is not None else {}
    request = urllib.request.Request(url, data=data, headers=headers, method=method)  # noqa: S310 — loopback stack URL
    with urllib.request.urlopen(request, timeout=RESET_TIMEOUT) as response:  # noqa: S310 — same
        body = response.read()
    return json.loads(body) if body else None


def _server_state(base_url: str) -> tuple[set[str], set[str]]:
    """The pieces of server state a test can leave behind: named presets and live snapshots.

    Config presets read from `/api/config` because that is the response the
    frontend itself grounds the preset picker in, so what this sees is what a
    page would load. Live snapshots are a separate store with their own
    endpoint, `/api/livepresets`, so they are read from there — a live snapshot
    a test saves never shows up under `/api/config`.
    """
    empty: tuple[set[str], set[str]] = (set(), set())
    config = _call(f"{base_url}/api/config", "GET")
    if not isinstance(config, dict):
        return empty
    fields = config["fields"]
    if not isinstance(fields, dict):
        return empty
    profiles = fields.get("profiles")
    if not isinstance(profiles, dict):
        return empty
    options = profiles["value"]["options"]
    livepresets = _call(f"{base_url}/api/livepresets", "GET")
    if not isinstance(livepresets, dict):
        return empty
    live = livepresets["presets"]
    if not isinstance(live, list):
        return empty
    # The unnamed default is not a preset a test could have saved, and it is not
    # deletable, so it never belongs in the set that gets diffed for cleanup.
    presets = {str(option["value"]) for option in options if isinstance(option, dict) and option.get("value")}
    names = {str(record["name"]) for record in live if isinstance(record, dict)}
    return presets, names


@pytest.fixture(scope="session")
def session_start(stack: stack_support.Stack) -> tuple[set[str], set[str]]:
    """What the server held before any test ran — the state `clean_slate` returns it to.

    Captured rather than assumed empty: the app imports the daemon's own presets
    at startup, and those are the stack's furniture, not a test's leavings.
    """
    return _server_state(stack.base_url)


def _raw(base_url: str, method: str, path: str, body: bytes | None = None, content_type: str | None = None) -> bytes:
    """Send one call whose body is not JSON to the running stack and return the raw answer, raising on a non-2xx."""
    conn = http.client.HTTPConnection(urllib.parse.urlsplit(base_url).netloc, timeout=RESET_TIMEOUT)
    try:
        conn.request(method, path, body=body, headers={"Content-Type": content_type} if content_type else {})
        response = conn.getresponse()
        answer = response.read()
    finally:
        conn.close()
    if response.status // 100 != 2:
        raise _ResetRefusedError(route=path, status=response.status, body=answer)
    return answer


class _ResetRefusedError(RuntimeError):
    """A call `clean_slate` makes to put the server back was refused, so the next test would inherit leavings."""

    def __init__(self, *, route: str, status: int, body: bytes) -> None:
        super().__init__(f"{route} refused the reset: {status} {body!r}")


class _ResetIncompleteError(RuntimeError):
    """The session-start state import left a preset as a test had it."""

    def __init__(self, *, presets: set[str]) -> None:
        super().__init__(f"after the import the server still holds presets {sorted(presets)}")


def _import_state(base_url: str, archive: bytes) -> None:
    """Upload `archive` to `POST /api/state-import`, the way the settings page's state import sends a file."""
    head = (
        f"--{STATE_BOUNDARY}\r\n"
        f'Content-Disposition: form-data; name="{STATE_FIELD}"; filename="{STATE_FILENAME}"\r\n'
        "Content-Type: application/zip\r\n\r\n"
    ).encode()
    body = head + archive + f"\r\n--{STATE_BOUNDARY}--\r\n".encode()
    _raw(base_url, "POST", "/api/state-import", body, f"multipart/form-data; boundary={STATE_BOUNDARY}")


@pytest.fixture(scope="session")
def session_archive(stack: stack_support.Stack) -> bytes:
    """The server's own stores as `GET /api/state-export` served them before any test ran.

    Importing it back replaces the preset store, so it is how `clean_slate`
    drops a preset a test saved. An export carries only a preset store the
    server has written, so the "(no preset)" switch writes it first: the switch
    adds no preset and sends the daemon no restore.
    """
    _call(f"{stack.base_url}/api/config/apply", "POST", {"switch_to": ""})
    return _raw(stack.base_url, "GET", "/api/state-export")


@pytest.fixture(autouse=True)
def clean_slate(stack: stack_support.Stack, session_start: tuple[set[str], set[str]], session_archive: bytes) -> None:
    """Put the server back to its session-start state, so no test inherits another's leavings."""
    base = stack.base_url
    # Also releases the filter uploads parked against those staged edits.
    _call(f"{base}/api/config/pending", "DELETE")
    presets, live = _server_state(base)
    started_with, live_at_start = session_start
    if presets - started_with:
        _import_state(base, session_archive)
        presets, live = _server_state(base)
        if presets - started_with:
            raise _ResetIncompleteError(presets=presets - started_with)
    for name in sorted(live - live_at_start):
        _call(f"{base}/api/livepresets/{urllib.parse.quote(name, safe='')}", "DELETE")


class _FormNotServedError(RuntimeError):
    """The app did not read the captured form within the ceiling, so the test would run on the small default."""

    def __init__(self) -> None:
        super().__init__(f"the app never read the captured {REAL_FORM_RELEASE} form within {FORM_SWITCH_TIMEOUT}s")


def _serve_real_form(stack: stack_support.Stack, *, on: bool) -> bool:
    """Have the HTTP fake serve the captured form, or the small default, and wait out the app's reads of it.

    The first read after the switch can be one already under way, so the app has taken the new form in once the
    third arrival lands behind the switch: arrivals are sequential and each is read whole before the next goes out.
    The arrivals write the fake's `_config_reads` through `NotifyingState`, which wakes the wait. Whether the count
    was reached when the wait ended; a timeout is quiet.
    """
    state = stack.http_state
    arrived = state["_config_reads"] + FORM_READS_AFTER_SWITCH
    state["_real_form"] = REAL_FORM_RELEASE if on else None
    with state.condition:
        return bool(state.condition.wait_for(lambda: state["_config_reads"] >= arrived, timeout=FORM_SWITCH_TIMEOUT))


def _staged_changes(page: Page, base_url: str) -> dict[str, str]:
    """The app's staged buffer as `GET /api/config/pending` answers it, flattened to one value per setting name."""
    buffer = page.request.get(f"{base_url}/api/config/pending").json()
    live = {f"{key}.{arg}": value for key, args in buffer["live"].items() for arg, value in args.items()}
    return {**buffer["http"], **live}


@pytest.fixture
def staged_changes(page: Page, stack: stack_support.Stack) -> Callable[[], dict[str, str]]:
    """A call that reads what the app holds staged, from the app and never from the page's copy."""
    return functools.partial(_staged_changes, page, stack.base_url)


@pytest.fixture(scope="module")
def real_form(stack: stack_support.Stack) -> Iterator[None]:
    """Have the HTTP fake serve HQPlayer's own 6.2.1 `/config` form for this module, the small default after it.

    Both switches wait for the app to have read the form asked for, so the module starts on the real form and the next
    module never starts on it.
    """
    try:
        if not _serve_real_form(stack, on=True):
            raise _FormNotServedError
        yield
    finally:
        _serve_real_form(stack, on=False)


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Headless chromium with software WebGL2, preferring the binary named by HQPTUNER_CHROMIUM."""
    with sync_playwright() as pw:
        launched = launch(pw)
        try:
            yield launched
        finally:
            launched.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    """A fresh context and page per test, closed at teardown."""
    context = browser.new_context()
    try:
        yield context.new_page()
    finally:
        context.close()
