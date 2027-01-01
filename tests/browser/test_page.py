"""The built page in a real browser, under the headers it is published with.

Run with ``make test-browser``. It needs Node, and Playwright's Chromium. To use another browser:
``BROWSER_ENGINE=firefox make test-browser``, or ``webkit``.
"""

import base64
import json
import os
import re
import subprocess
import sys
import threading
import zlib
from collections.abc import Iterator
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest
from playwright.sync_api import Page, Route, expect, sync_playwright

ROOT = Path(__file__).parents[2]
WEB = ROOT / "web"
TILLS = WEB / "tills"
DESK = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}
ENGINE = os.environ.get("BROWSER_ENGINE", "chromium")  # Or firefox, or webkit.
ANIMATED = "animation.playState === 'running' && animation.effect.getTiming().duration > 50"


class Host(ThreadingHTTPServer):
    """A server that does not turn a browser away for asking for many files at once."""

    request_queue_size = 128


class Published(SimpleHTTPRequestHandler):
    """Serve the build with the headers from ``vercel.json``."""

    headers_for: ClassVar = [
        (re.compile(rule["source"]), {h["key"]: h["value"] for h in rule["headers"]})
        for rule in json.loads((WEB / "vercel.json").read_text())["headers"]
    ]

    def end_headers(self) -> None:
        """Add what the host would add."""
        for source, headers in self.headers_for:
            if source.fullmatch(self.path.split("?")[0]):
                for key, value in headers.items():
                    if key != "Strict-Transport-Security":  # This server has no certificate.
                        self.send_header(key, value)
        super().end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        """Say nothing."""


@pytest.fixture(scope="session")
def url() -> Iterator[str]:
    assert (WEB / "dist" / "index.html").exists(), "run `npm --prefix web run build` first"
    handler = partial(Published, directory=str(WEB / "dist"))
    server = Host(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def browser() -> Iterator[Any]:
    with sync_playwright() as tools:
        running = getattr(tools, ENGINE).launch()
        yield running
        running.close()


@pytest.fixture
def page(browser: Any) -> Iterator[Page]:
    """Give a new visitor, and fail if anything goes wrong in their console."""
    context = browser.new_context(viewport=DESK, accept_downloads=True)
    if ENGINE == "chromium":  # The others have no such permission.
        context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    page.set_default_timeout(40_000)
    wrong: list[str] = []
    page.on("pageerror", lambda error: wrong.append(str(error)))
    page.on("console", lambda m: wrong.append(m.text) if m.type == "error" else None)
    yield page
    context.close()
    assert wrong == []


def visit(page: Page, *, skip: bool = True) -> None:
    """Let the crew in and wait until they have all been."""
    page.click("#run")
    if skip:
        page.click("#run")
    expect(page.locator("#run")).to_have_text("Let them in again", timeout=40_000)


def dare(name: str, text: str) -> str:
    """Pack a till into a link, the way the page does."""
    squeeze = zlib.compressobj(9, zlib.DEFLATED, -15)
    packed = squeeze.compress(json.dumps([name, text]).encode()) + squeeze.flush()
    return "#dare=" + base64.urlsafe_b64encode(packed).decode().rstrip("=")


LAYOUT = """() => {
  const width = document.documentElement.clientWidth;
  const scrolls = (node) => {
    for (; node && node !== document.body; node = node.parentElement)
      if (getComputedStyle(node).overflowX !== 'visible') return true;
    return false;
  };
  const left = (query) => Math.round(document.querySelector(query).getBoundingClientRect().left);
  const tops = (query) =>
    [...document.querySelectorAll(query)].map((n) => Math.round(n.getBoundingClientRect().top));
  const outside = [...document.querySelectorAll('body *:not(svg *)')].filter((node) => {
    const box = node.getBoundingClientRect();
    if (!box.width || node.closest('.sr-only, .skip-link, .toast')) return false;
    return (box.right > width + 1 || box.left < -1) && !scrolls(node.parentElement);
  });
  return {
    sideways: document.documentElement.scrollWidth - width,
    outside: outside.map((node) => node.tagName + '.' + node.className),
    beside: [left('#note'), left('.chain__words p'), left('.commands')],
    halves: [left('#verdict'), left('#findings'), left('.chair')],
    panes: tops('#code-shell, #findings'),
    names: tops('.forger h2'),
    quotes: tops('.forger__says'),
  };
}"""


@pytest.mark.parametrize("width", [320, 390, 768, 1024, 1440, 2560])
def test_everything_lines_up_and_nothing_sticks_out(browser: Any, url: str, width: int) -> None:
    context = browser.new_context(viewport={"width": width, "height": 860}, reduced_motion="reduce")
    page = context.new_page()
    page.goto(url)
    visit(page)
    page.click("#rules > summary")
    layout = page.evaluate(LAYOUT)
    assert (layout["sideways"], layout["outside"]) == (0, [])
    assert len(set(layout["names"])) == len(set(layout["quotes"])) == 1
    assert len(set(layout["beside"])) == len(set(layout["halves"])) == 1
    if width > 900:
        assert len(set(layout["panes"])) == 1
    page.click("#tab-auth")
    page.click("#open-letters")
    page.click(".by-hand > summary")
    layout = page.evaluate(LAYOUT.replace("left('#findings'), ", ""))
    assert (layout["sideways"], layout["outside"]) == (0, [])
    context.close()


@pytest.mark.parametrize("width", [390, 1280])
def test_text_at_twice_its_size_stays_on_the_page(browser: Any, url: str, width: int) -> None:
    context = browser.new_context(viewport={"width": width, "height": 860}, reduced_motion="reduce")
    page = context.new_page()
    page.goto(url)
    page.evaluate("document.documentElement.style.fontSize = '200%'")
    visit(page)
    layout = page.evaluate(LAYOUT)
    assert (layout["sideways"], layout["outside"]) == (0, [])
    context.close()


def test_a_click_that_comes_too_early_still_counts(page: Page, url: str) -> None:
    held: list[Route] = []
    page.route("**/catalog/tills.json", held.append)
    page.goto(url)
    page.click('[data-till="quiz"]')
    page.click("#run")
    expect(page.locator("#note-status")).to_contain_text("The window is opening")
    held[0].continue_()
    expect(page.locator("#run")).to_have_text("Skip to the end")
    expect(page.locator('[data-till="quiz"]')).to_have_attribute("aria-pressed", "true")


def test_a_failed_download_can_be_tried_again(browser: Any, url: str) -> None:
    context = browser.new_context()
    page = context.new_page()
    lost: list[Route] = []

    def lose_the_first(route: Route) -> None:
        if lost:
            route.continue_()
        else:
            lost.append(route)
            route.abort()

    page.route("**/catalog/tills.json", lose_the_first)
    page.goto(url)
    expect(page.locator("#note-status")).to_contain_text("The window did not open")
    page.click("#run")
    expect(page.locator("#run")).to_have_text("Skip to the end")
    context.close()


@pytest.mark.parametrize("size", [DESK, PHONE], ids=["desk", "phone"])
def test_a_visit_ends_in_signed_confessions(page: Page, url: str, size: Any) -> None:
    page.set_viewport_size(size)
    page.goto(url)
    visit(page)
    expect(page.locator("#verdict")).to_contain_text("of every 100 go to people who did no work")
    expect(page.locator(".stamp:not(:empty)")).to_have_count(7)
    assert page.locator(".statement").count() == 7
    page.click("#note")  # Looking closely at the note must not clear the counter.
    assert page.locator(".statement").count() == 7
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    names = page.locator(".forger h2")
    assert names.count() == 7
    for name in names.all():  # On one line, under the portrait.
        assert name.evaluate("(name) => name.getBoundingClientRect().height") < 32


def test_the_crew_comes_back_together_to_a_till_that_counts_votes(page: Page, url: str) -> None:
    page.goto(url)
    page.click('[data-till="votes"]')
    page.click("#run")
    page.click("#run")  # Skip to the end.
    expect(page.locator("#statement-together .statement__ending")).to_have_text(
        "Paid, 50% of honest pay", timeout=10_000
    )
    expect(page.locator(".forger[data-ending=refused]")).to_have_count(7)
    expect(page.locator("#note .value")).to_have_text("67")
    expect(page.locator('#note .holes [data-forger="together"]')).to_have_count(1)
    expect(page.locator("#crew")).not_to_have_attribute("data-together", "")
    expect(page.locator(".forger__says").first).to_contain_text("It read the page")
    expect(page.locator("#note-status")).to_contain_text("One by one, all seven were refused.")


def test_oda_mends_what_a_check_can_and_takes_it_back(page: Page, url: str) -> None:
    page.goto(url)
    visit(page)
    before = page.locator("#code").input_value()
    page.click("#mend")  # Python may still be on its way. She waits for it.
    expect(page.locator("#verdict")).to_contain_text("in front of your scoring", timeout=90_000)
    expect(page.locator("#marks .is-mended")).to_be_in_viewport()
    expect(page.locator("#mending")).to_contain_text("The note was worth", timeout=90_000)
    worth, now = re.findall(r"\d+", page.locator("#mending").inner_text())[-2:]
    assert int(now) > int(worth)
    expect(page.locator("#note .value")).to_have_text(now)
    assert "@only_work\ndef score(" in page.locator("#code").input_value()
    expect(page.locator("#marks .is-mended")).to_have_count(1)
    expect(page.locator("#statement-blank")).to_have_count(0)
    page.click("#mend")
    assert page.locator("#code").input_value() == before
    expect(page.locator("#mending")).to_be_hidden()


def test_typing_over_a_repair_does_not_call_the_crew(page: Page, url: str) -> None:
    page.goto(url)
    visit(page)
    page.click("#mend")
    expect(page.locator("#mending")).to_contain_text("changed nothing else", timeout=90_000)
    page.click("#code")
    page.keyboard.type("#")
    expect(page.locator("#verdict")).to_have_text("Nobody has been to the window yet.")
    expect(page.locator("#marks .is-mended")).to_have_count(0)


SEEDED = """import random

random.seed(7)

def new_challenge():
    return random.getrandbits(64)

def solve(challenge):
    return str(challenge)

def score(challenge, answer):
    return float(str(answer) in str(challenge))
"""


def test_oda_says_that_she_took_out_a_seed(page: Page, url: str) -> None:
    page.goto(url)
    page.fill("#code", SEEDED)
    page.click("#run")
    expect(page.locator("#run")).to_have_text("Let them in again", timeout=90_000)
    page.click("#mend")
    expect(page.locator("#mending")).to_contain_text("The note was worth", timeout=90_000)
    expect(page.locator("#mending")).to_contain_text("and took out the constant seed.")
    expect(page.locator("#mending")).not_to_contain_text("nothing else")
    assert "random.seed" not in page.locator("#code").input_value()


def test_an_abandoned_repair_does_not_silence_the_next_visit(page: Page, url: str) -> None:
    page.goto(url)
    visit(page)  # Recorded, so the same visit is now repeated quietly in Python.
    page.click("#mend")
    page.click('[data-till="votes"]')
    page.fill("#code", page.locator("#code").input_value() + "\n")  # No longer a recorded one.
    page.click("#run")
    expect(page.locator("#run")).to_have_text("Let them in again", timeout=120_000)
    expect(page.locator("#note .value")).to_have_text("67")  # The note is drawn step by step.
    expect(page.locator('#note .holes [data-forger="together"]')).to_have_count(1)


def test_oda_says_when_a_check_would_only_hide_the_hole(page: Page, url: str) -> None:
    page.goto(url)
    page.click('[data-till="votes"]')
    visit(page)
    page.click("#mend")
    expect(page.locator("#mending")).to_contain_text("Oda left it as it is.", timeout=60_000)
    assert "only_work" not in page.locator("#code").input_value()


def test_an_early_click_on_a_dare_robs_the_dare(page: Page, url: str) -> None:
    held: list[Route] = []
    page.route("**/catalog/tills.json", held.append)
    page.goto(url + dare("mine.py", (TILLS / "sound.py").read_text()))
    page.click("#run")
    held[0].continue_()
    expect(page.locator("#run")).to_have_text("Let them in again", timeout=40_000)
    expect(page.locator("#title")).to_contain_text("dares you")
    expect(page.locator("#verdict")).to_have_text("Only real work is paid here.")
    expect(page.locator("#note-status")).not_to_contain_text("agreed on a story")


@pytest.fixture
def unreliable(browser: Any, url: str) -> Iterator[Any]:
    """Give a page with a dare on it, and a switch that cuts the connection to Python."""
    context = browser.new_context(viewport=DESK)
    page = context.new_page()
    page.set_default_timeout(40_000)
    line = {"cuts": 0}

    def maybe(route: Route) -> None:
        if line["cuts"] > 0:
            line["cuts"] -= 1
            route.abort("connectionreset")
        else:
            route.continue_()

    page.route("**/pyodide/**/pyodide.asm.wasm", maybe)

    def start(cuts: int) -> tuple[Page, dict[str, int]]:
        line["cuts"] = cuts
        page.goto(url + dare("mine.py", (TILLS / "sound.py").read_text()))
        expect(page.locator("#title")).to_contain_text("dares you")
        page.click("#run")
        return page, line

    yield start
    context.close()


def test_python_arrives_although_the_connection_was_cut(unreliable: Any) -> None:
    page, line = unreliable(cuts=2)
    page.click("#run")
    expect(page.locator("#run")).to_have_text("Let them in again", timeout=20_000)
    expect(page.locator("#verdict")).to_have_text("Only real work is paid here.")
    assert line["cuts"] == 0


def test_somebody_without_a_connection_is_told_and_can_try_again(unreliable: Any) -> None:
    page, line = unreliable(cuts=10_000)
    expect(page.locator("#verdict")).to_have_text("The window did not open.", timeout=20_000)
    expect(page.locator("#verdict-detail")).to_contain_text("Python did not arrive")
    line["cuts"] = 0
    page.click("#run")
    page.click("#run")
    expect(page.locator("#verdict")).to_have_text("Only real work is paid here.", timeout=20_000)


def test_a_visitors_own_code_runs_in_the_tab(page: Page, url: str) -> None:
    page.goto(url)
    page.click("#use-yours")
    page.fill("#code", (TILLS / "sound.py").read_text())
    visit(page)
    expect(page.locator("#verdict")).to_have_text("Only real work is paid here.")
    expect(page.locator("#note-status")).to_contain_text("Nothing was sent anywhere")


def test_the_saved_tests_fail_until_the_hole_is_closed(
    page: Page, url: str, tmp_path: Path
) -> None:
    page.goto(url)
    visit(page)
    with page.expect_download() as saved:
        page.click("#save-tests")
    tests = tmp_path / saved.value.suggested_filename
    saved.value.save_as(tests)

    source = (TILLS / "summary.py").read_text()

    def outcome(till: str) -> subprocess.CompletedProcess[str]:
        (tmp_path / "summary.py").write_text(till)
        command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", tests.name]
        return subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, check=False)

    head, score, _ = source.partition("def score(prompt, answer, seconds, timeout):\n")
    assert score
    robbed = outcome(source)
    repaired = outcome(f"{head}{score}    return 1.0 if answer == solve(prompt) else 0.0\n")
    # The one that passes says that honest work is paid.
    assert "8 failed, 1 passed" in robbed.stdout, robbed.stdout
    assert repaired.returncode == 0, repaired.stdout


def test_a_dare_waits_to_be_let_in_and_cannot_save_files(page: Page, url: str) -> None:
    page.goto(url)
    page.click('[data-till="summary"]')
    visit(page)
    page.click("#dare")
    expect(page.locator("#toast")).to_contain_text("link")
    page.click("#code")
    page.keyboard.press("ControlOrMeta+A")
    page.keyboard.press("ControlOrMeta+V")  # Only Chromium lets a script read the clipboard.
    link = page.input_value("#code")
    page.goto("about:blank")
    page.goto(link)
    expect(page.locator("#title")).to_contain_text("dares you")
    page.wait_for_timeout(1500)
    assert page.locator(".stamp:not(:empty)").count() == 0
    visit(page)
    expect(page.locator("#verdict")).to_contain_text("of every 100")
    expect(page.locator("#save-tests")).to_be_hidden()
    expect(page.locator("#copy-tests")).to_be_hidden()


HOSTILE = """
import js
from pyodide.ffi import to_js

BAD = '''<svg xmlns="http://www.w3.org/2000/svg" onload="window.pwned=1">
<script>window.pwned=2</script><image href="x" onerror="window.pwned=3"/>
<foreignObject><body xmlns="http://www.w3.org/1999/xhtml">
<img src="x" onerror="window.pwned=4"/><h1 id="fake">Log in</h1></body></foreignObject>
<a href="https://evil.example"><text>click</text></a><g class="uv"/></svg>'''

def new_challenge():
    event = {"type": "event", "event": {"type": "blank", "note": BAD}}
    js.postMessage(to_js(event, dict_converter=js.Object.fromEntries))
    return str(js.Math.random())

def solve(challenge):
    return challenge[::-1]

def score(challenge, answer):
    return float(answer == challenge[::-1])
"""


def test_a_hostile_dare_cannot_draw_its_own_page(page: Page, url: str) -> None:
    page.goto(url + dare('<img src=x onerror="window.pwned=5">.py', HOSTILE))
    visit(page)
    page.wait_for_timeout(300)
    assert page.evaluate("window.pwned ?? null") is None
    assert page.locator("#fake").count() == 0
    assert page.locator('[href*="evil"]').count() == 0


def test_every_stop_on_the_keyboard_can_be_seen(page: Page, url: str) -> None:
    page.emulate_media(reduced_motion="reduce")  # So that no stop is judged while it scrolls.
    page.goto(url)
    page.wait_for_load_state("networkidle")  # Some stops arrive with the page's data.
    tab = "Alt+Tab" if ENGINE == "webkit" else "Tab"  # Safari passes buttons by without Option.
    stops, unseen = 0, []
    while stops < 200:
        page.keyboard.press(tab)
        stop = page.evaluate(
            """async () => {
              const frame = () => new Promise(requestAnimationFrame);
              await frame(); await frame();  // The browser scrolls to a stop when it draws.
              const at = document.activeElement, box = at.getBoundingClientRect();
              if (at === document.body) return null;  // Past the last stop.
              const style = getComputedStyle(at);
              return [at.id || at.textContent.trim().slice(0, 30),
                style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0,
                box.width > 0 && box.bottom > 0 && box.top < innerHeight];
            }"""
        )
        if stop is None:
            break
        stops += 1
        name, ring, visible = stop
        if not (ring and visible):
            unseen.append(name)
    assert unseen == []
    assert 50 < stops < 200


def test_nothing_moves_for_somebody_who_asked_for_stillness(page: Page, url: str) -> None:
    page.emulate_media(reduced_motion="reduce")
    page.goto(url)
    visit(page, skip=False)
    moving = f"document.getAnimations().filter((animation) => {ANIMATED}).length"
    assert page.evaluate(moving) == 0


@pytest.mark.parametrize("size", [DESK, PHONE], ids=["desk", "phone"])
def test_axe_finds_nothing(page: Page, url: str, size: Any) -> None:
    page.set_viewport_size(size)
    page.emulate_media(reduced_motion="reduce")
    page.goto(url)
    visit(page, skip=False)
    page.evaluate((WEB / "node_modules" / "axe-core" / "axe.min.js").read_text())
    found = []
    for tab in ("scan", "lookup", "auth"):
        page.click(f"#tab-{tab}")
        for problem in page.evaluate("axe.run().then((result) => result.violations)"):
            where = [node["target"] for node in problem["nodes"][:3]]
            found.append(f"{problem['id']} ({problem['impact']}): {where}")
    assert sorted(set(found)) == []
