"""Shoot the film: the real page and the real command line, between the cards of a silent movie.

Everything on screen is the product running. The cards, the sounds and the piano are made here.

    make film            # web/public/demo.mp4 and web/public/og-card.png
    make film SCENES="window chain"     # only look at some scenes, in .cache/film/

Needs ffmpeg and Playwright's Chromium (``uvx playwright install chromium``).
"""

import argparse
import asyncio
import base64
import functools
import http.server
import json
import math
import os
import pty
import shutil
import subprocess
import threading
import wave
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pyte
from playwright.async_api import Browser, Page, async_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST, WORK = ROOT / "web" / "dist", ROOT / ".cache" / "film"
WIDTH, HEIGHT, SCALE, FPS = 1440, 810, 4 / 3, 24
RATE = 44_100
BAIZE, PAPER, SOFT, INK = "#1f4a3f", "#eef1e8", "#b9d0c3", "#17233f"


@dataclass
class Take:
    """One scene as it was shot: pictures with their times, and what was heard."""

    frames: list[tuple[float, bytes]] = field(default_factory=list)
    sounds: list[tuple[float, str]] = field(default_factory=list)
    start: float = 0.0
    end: float = 0.0


# -- the stage ---------------------------------------------------------------------------------


def serve() -> str:
    """Serve the built page from this process and return its address."""
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *_: None})
    handler = functools.partial(quiet, directory=str(DIST))
    http.server.ThreadingHTTPServer.request_queue_size = 128  # It refuses the sixth visitor.
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/"


POINTER = """
window.heard = [];
addEventListener("DOMContentLoaded", () => {
  const hand = document.createElement("div");
  hand.id = "pointer";
  hand.style.cssText = `position:fixed;z-index:99;left:0;top:0;width:26px;height:26px;
    border:3px solid #b3262e;border-radius:50%;background:rgb(179 38 46/.18);opacity:0;
    pointer-events:none;transition:transform .55s cubic-bezier(.4,0,.2,1),opacity .2s`;
  document.body.append(hand);
  document.documentElement.style.scrollBehavior = "auto";
  const style = document.createElement("style");
  style.textContent = "::-webkit-scrollbar{display:none}";
  document.head.append(style);
  new MutationObserver((changes) => {
    for (const { target } of changes) {
      const card = target.closest?.("[data-forger-card]");
      if (card === null || card === undefined || card.told === card.dataset.state) continue;
      card.told = card.dataset.state;
      if (card.dataset.state === "window") heard.push([Date.now() / 1000, "slide"]);
      if (card.dataset.state !== "done") continue;
      const kept = ["refused", "tipped"].includes(card.dataset.ending);
      heard.push([Date.now() / 1000, kept ? "stamp" : "punch"]);
    }
  }).observe(document.body, { attributes: true, attributeFilter: ["data-state"], subtree: true });
});
"""


async def point(page: Page, selector: str, *, click: bool = True) -> None:
    """Move the pointer to something, and press it."""
    box = await page.locator(selector).first.bounding_box()
    assert box is not None, selector
    x, y = box["x"] + min(box["width"] / 2, 120), box["y"] + box["height"] / 2
    await page.evaluate(
        "([x, y]) => { const p = document.getElementById('pointer'); p.style.opacity = 1;"
        "p.style.transform = `translate(${x - 13}px, ${y - 13}px)` }",
        [x, y],
    )
    await page.wait_for_timeout(700)
    if click:
        await page.evaluate("document.getElementById('pointer').style.opacity = 0")
        await page.locator(selector).first.click()


async def glide(page: Page, selector: str, *, above: int = 40, seconds: float = 1.1) -> None:
    """Scroll the way a camera moves: slow, fast, slow."""
    await page.evaluate(
        """([selector, above, ms]) => new Promise((done) => {
          const from = scrollY, began = performance.now();
          const to = document.querySelector(selector).getBoundingClientRect().top + from - above;
          const step = (now) => {
            const t = Math.min((now - began) / ms, 1);
            scrollTo(0, from + (to - from) * (t < .5 ? 2 * t * t : 1 - 2 * (1 - t) ** 2));
            t < 1 ? requestAnimationFrame(step) : done();
          };
          requestAnimationFrame(step);
        })""",
        [selector, above, seconds * 1000],
    )


async def visited(page: Page, *, skip: bool) -> None:
    """Let the crew in and wait until everybody has been at the window."""
    await page.click("#run")
    if skip:
        await page.click("#run")
    await page.wait_for_function("document.getElementById('run').textContent.endsWith('again')")


# -- the cards ---------------------------------------------------------------------------------


def card(lines: str, person: str = "", small: str = "") -> str:
    """Return one intertitle as a page."""
    face = f'<svg viewBox="0 0 184 232"><use href="/crew/{person}.svg#p"/></svg>' if person else ""
    return f"""<!doctype html><meta charset="utf-8"><style>
@font-face{{font-family:Besley;src:url(/fonts/besley-var.woff2);font-weight:400 900}}
@font-face{{font-family:Besley;src:url(/fonts/besley-italic-var.woff2);font-weight:400 900;
font-style:italic}}
body{{margin:0;height:100vh;box-sizing:border-box;padding:34px;background:{BAIZE};color:{PAPER};
font-family:Besley;animation:lamp 1.7s steps(7) infinite}}
main{{height:100%;box-sizing:border-box;display:flex;align-items:center;justify-content:center;
gap:72px;padding:40px 96px;border:2px solid {SOFT};outline:1px solid {SOFT};outline-offset:-10px}}
svg{{width:370px;flex:none;fill:{PAPER}}}
h1{{margin:0;font-size:{62 if person else 68}px;line-height:1.16;letter-spacing:-.6px;
font-weight:700;max-width:{"11em" if person else "16em"};
text-align:{"left" if person else "center"}}}
p{{margin:22px 0 0;color:{SOFT};font:italic 31px/1.4 Besley;
text-align:{"left" if person else "center"}}}
@keyframes lamp{{0%{{filter:brightness(1)}}23%{{filter:brightness(.975)}}
51%{{filter:brightness(1.02)}}78%{{filter:brightness(.985)}}}}
</style><main>{face}<div><h1>{lines}</h1>{f"<p>{small}</p>" if small else ""}</div></main>"""


CARDS: dict[str, tuple[float, str]] = {
    "title": (
        3.8,
        card(
            "The Counterfeiters",
            "burr",
            "A true story about your scoring function, by SubnetReady.",
        ),
    ),
    "problem": (
        5.4,
        card(
            "On Bittensor, a subnet pays strangers for work.",
            small="One function in your validator decides who gets the money.",
        ),
    ),
    "crew": (
        4.2,
        card("Seven people would like to be paid without doing any work.", "blank"),
    ),
    "confess": (
        4.4,
        card(
            "Everyone who is paid signs a confession.",
            "hester",
            "The fake answer, the line that paid for it, and a test that fails until you fix it.",
        ),
    ),
    "mend": (
        4.2,
        card(
            "Oda mends what a check can mend.",
            "oda",
            "She is the one who does the work. Then the crew goes back in.",
        ),
    ),
    "repair": (
        3.8,
        card("The rest is for you: pay only for what is true."),
    ),
    "together": (
        4.6,
        card(
            "Some scorers let miners vote on what is true.",
            "hester",
            "So they come back together, and tell the same story.",
        ),
    ),
    "chained": (
        4.8,
        card(
            "Was it only theatre? We registered the crew as miners on a local Bittensor chain.",
            small="One honest miner, seven forgers, and the chain's own incentive.",
        ),
    ),
    "home": (
        4.4,
        card(
            "They make house calls.",
            "reams",
            "Your file, your Python, your packages. No keys, no wallet, no network.",
        ),
    ),
    "vernon": (
        4.6,
        card(
            "Then there is the code itself.",
            "ten",
            "Vernon Ten is v10 of the SDK. He is retired, and he still writes from memory.",
        ),
    ),
    "post": (
        3.8,
        card("And the letters your miner answers.", "pell", "Fourteen requests. Three are real."),
    ),
    "wager": (
        3.8,
        card("Sure that yours is safe?", "ampersand", "Put it in a link, and dare somebody."),
    ),
    "work": (
        5.6,
        card(
            "In your terminal, in your tests, on every pull request, and beside your coding agent.",
            small="Open source, Apache 2.0. One command, nothing to sign up for.",
        ),
    ),
    "end": (
        5.6,
        card(
            "Seven forgers failing proves nothing about the eighth.",
            "burr",
            "subnetready.vercel.app<br>github.com/0xuser64bit/SubnetReady",
        ),
    ),
}


# -- the scenes --------------------------------------------------------------------------------


async def window_scene(page: Page) -> None:
    """Show seven forgers at the window, in the time they really take."""
    await page.wait_for_timeout(1300)
    await point(page, "#run")
    await page.wait_for_function("document.getElementById('run').textContent.endsWith('again')")
    await page.wait_for_timeout(1700)


async def confession_scene(page: Page) -> None:
    """Read one confession, then hold the lamp over the note."""
    await glide(page, "#statements-section", above=10)
    await page.wait_for_timeout(2600)
    await point(page, ".statement details summary")
    await page.wait_for_timeout(2600)
    await glide(page, "#top", above=0, seconds=1.0)
    await point(page, "#lamp")
    await page.wait_for_timeout(2500)


async def mend_scene(page: Page) -> None:
    """Let Oda write the checks, and see what the note is worth after them."""
    await page.wait_for_timeout(900)
    await point(page, "#mend")
    await page.wait_for_function("document.querySelector('.is-mended') !== null")
    await page.wait_for_timeout(3000)
    await glide(page, "#top", above=0, seconds=1.0)
    await page.wait_for_function(
        "document.getElementById('mending').textContent.includes('now worth')"
    )
    await page.wait_for_timeout(2400)


async def together_scene(page: Page) -> None:
    """Show seven people refused one by one, and paid as a crowd."""
    await page.wait_for_timeout(600)
    await point(page, "#run")
    await page.wait_for_function("document.getElementById('run').textContent.endsWith('again')")
    await page.wait_for_timeout(2600)


async def repair_scene(page: Page) -> None:
    """Show the same seven at a till that only pays for work."""
    await page.wait_for_timeout(500)
    await point(page, '[data-till="sound"]')
    await page.wait_for_timeout(500)
    await point(page, "#run")
    await page.wait_for_timeout(4200)
    await page.click("#run")
    await page.wait_for_function("document.getElementById('run').textContent.endsWith('again')")
    await page.wait_for_timeout(1800)


async def chain_scene(page: Page) -> None:
    """Show the torn note, and make it whole."""
    await page.wait_for_timeout(3600)
    await point(page, '[data-scorer-choice="sound"]')
    await page.wait_for_timeout(3400)


async def vernon_scene(page: Page) -> None:
    """Find the calls that do not exist, and rewrite the ones that are certain."""
    await page.wait_for_timeout(3000)
    await point(page, "#apply-fixes")
    await page.wait_for_function(
        "document.getElementById('apply-fixes').hidden || "
        "document.getElementById('apply-fixes').textContent[0] === 'U'"
    )
    await page.wait_for_timeout(2400)


async def post_scene(page: Page) -> None:
    """Pick three letters, and get one of them wrong."""
    await page.wait_for_timeout(1500)
    for letter in ("signed", "whitespace", "sender"):
        await point(page, f"#letter-{letter}")
    await point(page, "#open-letters")
    await page.wait_for_timeout(3000)


async def dare_scene(page: Page) -> None:
    """Open a link that somebody sent."""
    await page.wait_for_timeout(4200)


async def terminal_scene(page: Page) -> None:
    """Show what the command prints, as fast as it can be read."""
    await page.evaluate("play()")
    await page.wait_for_function("window.finished === true")
    await page.wait_for_timeout(4200)


async def _ready(page: Page) -> None:
    await page.wait_for_function("document.querySelectorAll('.finding').length > 0")


async def _robbed(page: Page) -> None:
    await visited(page, skip=True)


async def _at_the_desk(page: Page) -> None:
    """Wait for Python, which Oda needs, before the camera runs."""
    await visited(page, skip=True)
    await page.wait_for_function("document.getElementById('burr-tries').textContent !== '0'")
    await glide(page, "#statements-section", above=10, seconds=0.01)


async def _at_the_votes(page: Page) -> None:
    await page.click('[data-till="votes"]')


async def _at_chain(page: Page) -> None:
    await glide(page, "#chain", above=0, seconds=0.01)


async def _at_vernon(page: Page) -> None:
    await _ready(page)
    await page.click("#tab-lookup")  # Fetch Python before the camera runs.
    await page.wait_for_function("document.querySelector('.lookup__head') !== null")
    await page.click("#tab-scan")
    await glide(page, ".vernon", above=36, seconds=0.01)


async def _at_post(page: Page) -> None:
    await _ready(page)
    await page.click("#tab-auth")
    await glide(page, ".post", above=10, seconds=0.01)


async def _dared(page: Page) -> None:
    sound = (ROOT / "web" / "tills" / "sound.py").read_text()
    link = await page.evaluate(
        """async (text) => {
          const bytes = new Blob([JSON.stringify(["my_subnet.py", text])]).stream();
          const packed = bytes.pipeThrough(new CompressionStream("deflate-raw"));
          const all = new Uint8Array(await new Response(packed).arrayBuffer());
          return "#dare=" + btoa(String.fromCharCode(...all))
            .replaceAll("+", "-").replaceAll("/", "_").replaceAll("=", "");
        }""",
        sound,
    )
    await page.evaluate("(hash) => { location.hash = hash }", link)
    await page.wait_for_function("document.body.classList.contains('dared')")


async def _nothing(_: Page) -> None:
    return None


Act = Callable[[Page], Awaitable[None]]
SCENES: dict[str, tuple[Act, Act]] = {
    "window": (_nothing, window_scene),
    "confession": (_robbed, confession_scene),
    "mended": (_at_the_desk, mend_scene),
    "repaired": (_nothing, repair_scene),
    "voting": (_at_the_votes, together_scene),
    "chain": (_at_chain, chain_scene),
    "terminal": (_nothing, terminal_scene),
    "fixing": (_at_vernon, vernon_scene),
    "letters": (_at_post, post_scene),
    "dare": (_dared, dare_scene),
}
ORDER = (
    "title", "problem", "crew", "window", "confess", "confession", "mend", "mended", "repair",
    "repaired", "together", "voting", "chained", "chain", "home", "terminal", "vernon", "fixing",
    "post", "letters", "wager", "dare", "work", "end",
)  # fmt: skip


# -- the terminal ------------------------------------------------------------------------------


def run_in_terminal(command: list[str], *, columns: int = 110, rows: int = 400) -> pyte.Screen:
    """Run a command in a real pseudo-terminal and return what the screen shows."""
    screen = pyte.Screen(columns, rows)
    stream = pyte.ByteStream(screen)
    environment = {
        **os.environ,
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "COLUMNS": str(columns),
        "LINES": "50",
    }
    environment.pop("NO_COLOR", None)
    main, worker = pty.openpty()
    with subprocess.Popen(
        command, stdin=worker, stdout=worker, stderr=worker, env=environment, cwd=ROOT / "web/tills"
    ) as process:
        os.close(worker)
        while True:
            try:
                data = os.read(main, 65_536)
            except OSError:
                break
            if not data:
                break
            stream.feed(data)
        process.wait()
    os.close(main)
    return screen


def terminal_page() -> str:
    """Return a page that types a command and prints what it really printed."""
    screen = run_in_terminal(["subnetready", "forge", "summary.py"])
    last = screen.cursor.y
    rows = [
        [
            [c.data, c.fg, c.bg, int(c.bold)]
            for c in (screen.buffer[y][x] for x in range(screen.columns))
        ]
        for y in range(last)
    ]
    return f"""<!doctype html><meta charset="utf-8"><style>
body{{margin:0;height:100vh;background:{BAIZE};display:grid;place-items:center}}
canvas{{border-radius:8px;box-shadow:0 20px 40px rgb(0 0 0/.4)}}</style><canvas></canvas><script>
const ROWS={json.dumps(rows)}, CW=10.6, CH=21, SHOWN=34, PAD=16, S={SCALE};
const NAMES={{red:"#e0605f",green:"#7fbf7f",brown:"#d8b75c",cyan:"#7fc4cc",default:"#dfe5dc",
brightblack:"#8b958c"}};
const colour=(c,f)=>c==="default"?f:NAMES[c]??(/^[0-9a-f]{{6}}$/.test(c)?"#"+c:f);
const Q={{"▀":[1,1,0,0],"▄":[0,0,1,1],"▌":[1,0,1,0],"▘":[1,0,0,0],"▝":[0,1,0,0],"▖":[0,0,1,0],
"▗":[0,0,0,1],"▚":[1,0,0,1]}};
const canvas=document.querySelector("canvas"),W=CW*110+2*PAD,H=CH*SHOWN+2*PAD;
canvas.width=W*S;canvas.height=H*S;canvas.style.cssText=`width:${{W}}px;height:${{H}}px`;
const g=canvas.getContext("2d");g.scale(S,S);
const draw=(rows)=>{{g.fillStyle="#1b201e";g.fillRect(0,0,W,H);
 rows.slice(-SHOWN).forEach((row,j)=>row.forEach(([t,f,b,bold],i)=>{{
  const x=PAD+i*CW,y=PAD+j*CH,bg=colour(b,null);
  if(bg){{g.fillStyle=bg;g.fillRect(x,y,CW+.6,CH+.6)}}
  if(t===" ")return;
  g.fillStyle=colour(f,"#dfe5dc");
  const q=Q[t];
  if(q){{q.forEach((on,k)=>on&&g.fillRect(x+k%2*CW/2,y+(k>>1)*CH/2,CW/2+.6,CH/2+.6));return}}
  g.font=`${{bold?"700 ":""}}17px Menlo, monospace`;g.fillText(t,x,y+15.5)}}))}};
const line=(t)=>[...t].map((c)=>[c,"default","default",0]);
const wait=(ms)=>new Promise((r)=>setTimeout(r,ms));
draw([line("$ ")]);
async function play(){{
 const command="subnetready forge summary.py";
 for(let i=1;i<=command.length;i++){{draw([line("$ "+command.slice(0,i)+"█")]);await wait(38)}}
 await wait(350);
 const seen=[line("$ "+command)];
 const note=ROWS.findIndex((r)=>r.some((c)=>c[0]==="▀"));
 for(let i=0;i<ROWS.length;i++){{seen.push(ROWS[i]);draw(seen);
  await wait(i<12?230:i<note?62:i<note+23?34:300)}}
 window.finished=true}}
</script>"""


# -- the camera --------------------------------------------------------------------------------


async def shoot(browser: Browser, url: str, name: str) -> Take:
    """Shoot one scene or one card."""
    context = await browser.new_context(
        viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=SCALE
    )
    page = await context.new_page()
    take = Take()
    if name in CARDS:
        seconds, html = CARDS[name]
    else:
        seconds, html = 0.0, terminal_page() if name == "terminal" else ""
        await page.add_init_script(POINTER)
    if html:
        await page.route(
            "**/film", lambda route: route.fulfill(body=html, content_type="text/html")
        )
    await page.goto(f"{url}film" if html else url)
    await page.evaluate("document.fonts.ready.then(() => true)")
    before, act = SCENES.get(name, (_nothing, _nothing))
    await before(page)
    camera = await context.new_cdp_session(page)

    async def keep(event: dict[str, Any]) -> None:
        if take.end:  # A picture can arrive after the camera has stopped.
            return
        when = float(event["metadata"]["timestamp"])
        take.frames.append((when, base64.b64decode(event["data"])))
        await camera.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})

    keeping: list[asyncio.Task[None]] = []
    camera.on("Page.screencastFrame", lambda e: keeping.append(asyncio.create_task(keep(e))))
    await camera.send(
        "Page.startScreencast",
        {"format": "jpeg", "quality": 94, "maxWidth": 1920, "maxHeight": 1080},
    )
    take.start = await page.evaluate("Date.now() / 1000")
    if seconds:
        await page.wait_for_timeout(seconds * 1000)
    await act(page)
    take.end = await page.evaluate("Date.now() / 1000")
    await camera.send("Page.stopScreencast")
    await asyncio.gather(*keeping)  # The last picture is still being put away.
    heard = await page.evaluate("window.heard ?? []")
    take.sounds = [(when - take.start, kind) for when, kind in heard if when >= take.start]
    await context.close()
    return take


def develop(name: str, take: Take) -> float:
    """Turn the pictures of one scene into video, and return its length in seconds."""
    folder = WORK / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    frames = [(max(when, take.start), picture) for when, picture in take.frames]
    lines = ["ffconcat version 1.0"]
    for index, (when, picture) in enumerate(frames):
        (folder / f"{index:05}.jpg").write_bytes(picture)
        until = frames[index + 1][0] if index + 1 < len(frames) else take.end
        shown = max(until - (take.start if index == 0 else when), 0.001)
        lines += [f"file {index:05}.jpg", f"duration {shown:.4f}"]
    lines.append(f"file {len(frames) - 1:05}.jpg")
    (folder / "list.txt").write_text("\n".join(lines))
    count = round((take.end - take.start) * FPS)
    size = f"{round(WIDTH * SCALE)}:{round(HEIGHT * SCALE)}"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(folder / "list.txt"),
         "-vf", f"scale={size}:flags=lanczos,fps={FPS},format=yuv420p", "-frames:v", str(count),
         # Everybody who installs from the repository downloads this, so it has to be small.
         "-c:v", "libx264", "-preset", "slower", "-tune", "animation", "-crf", "33",
         str(WORK / f"{name}.mp4")],
        check=True,
    )  # fmt: skip
    return count / FPS


# -- the piano ---------------------------------------------------------------------------------

Sound = np.ndarray[Any, np.dtype[np.float64]]
CHORDS = {
    "C": (36, 43, (52, 55, 60)), "C7": (36, 43, (52, 58, 60)), "F": (41, 36, (53, 57, 60)),
    "Fm": (41, 36, (53, 56, 60)), "G7": (43, 38, (53, 55, 59)), "A7": (45, 40, (52, 55, 61)),
    "D7": (38, 45, (54, 57, 60)), "Am": (45, 40, (52, 57, 60)), "E7": (40, 47, (52, 56, 62)),
}  # fmt: skip
# Sixteen bars, each of them eight steps long. Zero holds the last note.
TUNE = (
    ("C", (76, 0, 79, 76, 0, 79, 84, 0)), ("A7", (81, 0, 79, 76, 0, 73, 76, 0)),
    ("D7", (78, 0, 81, 78, 0, 81, 86, 0)), ("G7", (83, 0, 81, 79, 0, 77, 74, 0)),
    ("C", (76, 0, 79, 76, 0, 79, 84, 0)), ("E7", (83, 0, 80, 76, 0, 80, 83, 0)),
    ("Am", (84, 0, 81, 76, 0, 72, 76, 0)), ("D7", (74, 0, 78, 81, 0, 78, 74, 0)),
    ("F", (77, 0, 81, 84, 0, 81, 77, 0)), ("Fm", (77, 0, 80, 84, 0, 80, 77, 0)),
    ("C", (76, 0, 79, 84, 0, 79, 76, 0)), ("A7", (73, 0, 76, 79, 0, 81, 79, 0)),
    ("D7", (78, 0, 76, 74, 0, 78, 81, 0)), ("G7", (83, 0, 79, 77, 0, 74, 71, 0)),
    ("C", (72, 0, 76, 79, 0, 84, 79, 0)), ("G7", (77, 0, 74, 71, 0, 67, 71, 0)),
)  # fmt: skip


def string(pitch: int, seconds: float, loud: float) -> Sound:
    """Strike one key of an upright that should have been tuned last year."""
    time = np.arange(int(seconds * RATE)) / RATE
    base = 440.0 * 2 ** ((pitch - 69) / 12)
    out = np.zeros_like(time)
    for cents in (-4.0, 3.5):
        for n in range(1, 13):
            pitch_n = base * 2 ** (cents / 1200) * n * math.sqrt(1 + 0.0004 * n * n)
            if pitch_n > RATE / 2.4:
                break
            level = math.exp(-0.42 * (n - 1)) * (0.35 if n in {7, 9} else 1)
            fade = np.exp(-time * (1.5 + base / 420 + 0.75 * n))
            out += level * fade * np.sin(2 * np.pi * pitch_n * time + n * cents)
    attack = np.minimum(time / 0.004, 1)
    release = np.clip((seconds - time) / 0.05, 0, 1)
    return np.asarray(out * attack * release * loud, dtype=np.float64)


def lay(track: Sound, at: float, sound: Sound) -> None:
    """Add a sound to the track at a time in seconds."""
    first = int(at * RATE)
    last = min(first + len(sound), len(track))
    if 0 <= first < last:
        track[first:last] += sound[: last - first]


def piano(seconds: float) -> Sound:
    """Play the tune for as long as the film lasts, and finish on the chord it began with."""
    track = np.zeros(int(seconds * RATE))
    step = 60 / 104 / 2
    bar = 8 * step
    bars = int((seconds - 2.5) / bar)
    keys = functools.cache(string)
    for index in range(bars):
        chord, tune = TUNE[index % len(TUNE)]
        low, other, upper = CHORDS[chord]
        begin = index * bar
        for beat in range(4):
            at = begin + beat * 2 * step
            if beat % 2 == 0:
                lay(track, at, keys(low if beat == 0 else other, 2.1 * step, 0.34))
            else:
                for pitch in upper:
                    lay(track, at, keys(pitch, 1.5 * step, 0.13))
        high = 12 if (index // len(TUNE)) % 2 else 0
        for place, pitch in enumerate(tune):
            if pitch:
                held = 2 if place + 1 < len(tune) and tune[place + 1] == 0 else 1
                swing = 0.16 * step if place % 2 else 0
                loud = 0.24 if place in {0, 3, 6} else 0.18
                lay(
                    track,
                    begin + place * step + swing,
                    keys(pitch - high, (held + 0.7) * step, loud),
                )
    for pitch in (36, 48, 55, 60, 64, 72):
        lay(track, bars * bar, keys(pitch, 2.4, 0.2))
    return track


def effect(kind: str) -> Sound:
    """Make the page's own sounds again, from the same recipe as ``web/src/sound.ts``."""
    dice = np.random.default_rng(7)

    def tone(start: float, end: float, seconds: float, level: float) -> Sound:
        time = np.arange(int(seconds * RATE)) / RATE
        pitch = start * (end / start) ** (time / seconds)
        fade = level * (0.0001 / level) ** (time / seconds)
        return np.asarray(np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * fade)

    def hiss(seconds: float, level: float) -> Sound:
        time = np.arange(int(seconds * RATE)) / RATE
        noise = np.diff(dice.uniform(-1, 1, len(time) + 1))
        return np.asarray(noise * level * (0.0001 / level) ** (time / seconds))

    track = np.zeros(int(0.3 * RATE))
    if kind == "slide":
        lay(track, 0, hiss(0.16, 0.05))
    if kind == "punch":
        lay(track, 0, tone(150, 48, 0.12, 0.6))
        lay(track, 0, hiss(0.035, 0.4))
        lay(track, 0.075, hiss(0.03, 0.16))
    if kind == "stamp":
        lay(track, 0, tone(96, 72, 0.16, 0.5))
    return track


def score(length: float, sounds: list[tuple[float, str]]) -> None:
    """Write the sound of the whole film."""
    music = piano(length)
    music *= 0.15 / max(float(np.max(np.abs(music))), 1e-9) * 2
    for at, kind in sounds:
        lay(music, at, effect(kind) * 0.38)
    edge = np.minimum(np.arange(len(music)) / RATE / 0.05, 1)
    data = (np.clip(music * edge, -1, 1) * 32_767).astype("<i2")
    with wave.open(str(WORK / "sound.wav"), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data.tobytes())


# -- the preview card --------------------------------------------------------------------------


async def preview(browser: Browser, url: str, target: Path) -> None:
    """Draw the picture that links to the page show: the note, after the visit."""
    page = await browser.new_page(viewport={"width": 1200, "height": 630})
    # Without Python the page shows the recorded visit, which its description is written from.
    await page.route("**/pyodide/**", lambda route: route.abort())
    await page.goto(url)
    await visited(page, skip=True)
    await page.evaluate("document.fonts.ready.then(() => true)")
    await page.evaluate(
        """() => {
          const note = document.querySelector("#note svg");
          document.body.innerHTML = `<div id="card"><h1>Seven forgers would like to be paid by
            your subnet.</h1><p>SubnetReady</p></div>`;
          document.getElementById("card").append(note);
          const style = document.createElement("style");
          style.textContent = `body{margin:0;background:#1f4a3f;color:#eef1e8}
            #card{position:relative;width:1200px;height:630px;overflow:hidden}
            #card h1{position:absolute;left:56px;top:36px;margin:0;width:830px;font-size:50px;
              line-height:1.12;letter-spacing:-.5px}
            #card p{position:absolute;right:56px;top:46px;font-weight:700;font-size:25px}
            #card svg.note{position:absolute;left:86px;top:180px;width:1030px;height:auto;
              transform:rotate(-1.6deg);filter:drop-shadow(0 16px 22px rgb(0 0 0/.42))}`;
          document.head.append(style);
        }"""
    )
    await page.wait_for_timeout(300)
    large = WORK / "card.png"
    await page.screenshot(path=str(large))
    await page.close()
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(large), "-vf",
         "split[a][b];[a]palettegen=128[p];[b][p]paletteuse=dither=none", str(target)],
        check=True,
    )  # fmt: skip


# -- the cut -----------------------------------------------------------------------------------


async def film(names: tuple[str, ...], *, whole: bool) -> None:
    """Shoot the scenes, develop them, and cut them together."""
    WORK.mkdir(parents=True, exist_ok=True)
    url = serve()
    camera_crews = asyncio.Semaphore(3)
    async with async_playwright() as tools:
        browser = await tools.chromium.launch()

        async def one(name: str) -> Take:
            async with camera_crews:
                return await shoot(browser, url, name)

        takes = await asyncio.gather(*(one(name) for name in names))
        if whole:
            await preview(browser, url, ROOT / "web" / "public" / "og-card.png")
        await browser.close()
    # Encoding takes every core there is, so it waits until nobody is filming.
    with ThreadPoolExecutor(max_workers=3) as darkroom:
        lengths = list(darkroom.map(develop, names, takes))
    at, sounds = 0.0, []
    for name, take, length in zip(names, takes, lengths, strict=True):
        print(f"{at:6.1f}s  {name:<11} {length:5.1f}s  {len(take.frames):4} pictures")
        sounds += [(at + when, kind) for when, kind in take.sounds]
        at += length
    score(at, sounds)
    (WORK / "cut.txt").write_text("".join(f"file {name}.mp4\n" for name in names))
    target = ROOT / "web" / "public" / "demo.mp4" if whole else WORK / "look.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(WORK / "cut.txt"),
         "-i", str(WORK / "sound.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", "-shortest", str(target)],
        check=True,
    )  # fmt: skip
    print(f"{target.relative_to(ROOT)}: {at:.0f} s, {target.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    """Shoot everything, or only the scenes that were named."""
    parser = argparse.ArgumentParser(description="Shoot the film.")
    parser.add_argument("scenes", nargs="*", help=f"any of: {' '.join(ORDER)}")
    scenes = tuple(parser.parse_args().scenes)
    if unknown := set(scenes) - set(ORDER):
        parser.error(f"no such scene: {', '.join(sorted(unknown))}")
    if not (DIST / "index.html").is_file():
        parser.error("build the page first: npm --prefix web run build")
    asyncio.run(film(scenes or ORDER, whole=not scenes))


if __name__ == "__main__":
    main()
