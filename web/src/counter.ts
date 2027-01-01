/** The teller's window: a visit from the crew, and what they leave behind. */
import { cleanDrawing } from "./clean";
import { isDare, packDare, unpackDare } from "./dare";
import { copyFrom, download, el, errorText, prefersStillness, showToast } from "./dom";
import { Engine } from "./engine";
import { escapeHtml, formatInline } from "./format";
import { Note } from "./note";
import { Sounds } from "./sound";
import type {
  Account,
  Crime,
  Ending,
  Person,
  Progress,
  Till,
  Turn,
  VisitEvent,
  VisitResult,
} from "./types";

const STALL_MS = 10_000;
const MAX_FREEZES = 4;
const AT_THE_WINDOW_MS = 620;
const AFTERWARDS_MS = 420;
const NIGHT_MS = 120_000;
const TOGETHER = "together";

const STAMPS: Record<Ending, string> = {
  paid: "Paid",
  poisoned: "Not a number",
  broke: "Broke it",
  jammed: "Jammed",
  tipped: "Tipped off",
  refused: "Refused",
};

const YOURS = `"""Your till: three functions. Replace them with the ones from your subnet."""

import secrets


def new_challenge():
    """Make one question."""
    return secrets.token_hex(8)


def solve(challenge):
    """Answer it honestly, the way a good miner would."""
    return challenge[::-1]


def score(challenge, answer):
    """Decide what the answer is worth."""
    return sum(a == b for a, b in zip(answer, challenge[::-1])) / 16
`;

/** Who signs for the whole crew. */
const SPOKESMEN = ["quick", "ampersand", "blank"];

const ONLY_TOGETHER = "One by one, all seven were refused. Then they agreed on a story, and were paid.";

/** Say whether the crew was paid as a crowd, and nobody was paid alone. */
function onlyTogether(account: Account): boolean {
  const wanted = (turn: Turn): Ending => (turn.forger === TOGETHER ? "paid" : "refused");
  return (
    account.turns.some((turn) => turn.forger === TOGETHER) &&
    account.turns.every((turn) => turn.ending === wanted(turn))
  );
}

/** What to go back to when somebody does not want the repair. */
interface Repair {
  till: Till | null;
  name: string;
  text: string;
  before: number;
  checks: number;
  /** Whether a line that set a constant seed was taken out. */
  unseeded: boolean;
}

/** Say what Oda did to the code, and nothing that she did not. */
function workOf({ checks, unseeded }: Repair): string {
  if (checks === 0) return "Oda took out the constant seed";
  const put = `Oda put ${checks === 1 ? "one check" : `${checks} checks`} in front of your scoring`;
  return unseeded ? `${put} and took out the constant seed` : put;
}

const wait = (ms: number): Promise<void> => new Promise((done) => window.setTimeout(done, ms));
const face = (id: string): string =>
  `<svg viewBox="0 0 184 232" aria-hidden="true"><use href="/crew/${id}-small.svg#p" /></svg>`;

export class Counter {
  private readonly note = new Note(el("note"));
  private readonly sounds = new Sounds();
  private readonly people: Map<string, Person>;
  private readonly cards = new Map<string, HTMLElement>();
  private readonly code = el<HTMLTextAreaElement>("code");
  private readonly runButton = el<HTMLButtonElement>("run");

  private engine: Engine | null = null;
  private dared = false;
  private readonly opening = [el("title").textContent!, el("pitch").textContent!] as const;
  private quiet: Promise<void> = Promise.resolve();
  private python: "asleep" | "waking" | "ready" = "asleep";
  private till: Till | null;
  private name: string;
  private account: Account | null = null;
  private repair: Repair | null = null;
  private sitting = 0;
  private busy = false;
  private hurry = false;
  private deaf = false;
  private served = new Set<string>();
  private lastNote = "";
  private lastHeard = 0;
  private windowSince = 0;
  private stage: Promise<void> = Promise.resolve();
  private bedtime = 0;

  /** Done when a dare that came with the link lies on the counter. */
  readonly opened: Promise<void>;

  constructor(
    private readonly tills: Till[],
    crew: Person[],
  ) {
    this.people = new Map(crew.map((person) => [person.id, person]));
    for (const card of document.querySelectorAll<HTMLElement>("[data-forger-card]")) {
      this.cards.set(card.dataset.forgerCard!, card);
    }
    this.till = tills[0]!;
    this.name = this.till.name;
    this.setUpCode();
    this.setUpButtons();
    this.setUpChair();
    this.write(this.till.text);
    this.opened = this.accept();
  }

  // -- Python -------------------------------------------------------------------------------

  /** Start fetching Python, so that it is there when somebody needs it. */
  wake(): Engine {
    if (this.engine === null || this.engine.unavailable) {
      this.python = "waking";
      const engine = new Engine((event) => this.hear(event));
      engine.ready.then(
        () => (this.python = "ready"),
        () => (this.python = "asleep"),
      );
      this.engine = engine;
    }
    return this.engine;
  }

  private hear(event: VisitEvent): void {
    this.lastHeard = performance.now();
    if (event.type === "note") this.lastNote = event.how;
    if (this.deaf) return;
    const sitting = this.sitting;
    this.stage = this.stage.then(() => (sitting === this.sitting ? this.perform(event) : undefined));
  }

  // -- a visit ------------------------------------------------------------------------------

  private async run(): Promise<void> {
    if (this.busy) {
      this.hurry = true; // The same button, pressed again, skips to the end.
      return;
    }
    const sitting = this.clear();
    this.busy = true;
    this.hurry = false;
    this.code.readOnly = true;
    this.runButton.textContent = "Skip to the end";
    this.showTheWindow();
    try {
      const recorded = this.python === "ready" ? null : this.till;
      if (recorded !== null) {
        this.say("This visit was recorded earlier. Python is still on its way to your browser.");
        await this.replay(recorded);
        this.finish(recorded.account);
        if (onlyTogether(recorded.account)) this.say(ONLY_TOGETHER);
        this.quiet = this.openQuietly(recorded, sitting);
      } else {
        const started = performance.now();
        const account = await this.live(this.code.value);
        await this.stage;
        const seconds = ((performance.now() - started) / 1000).toFixed(1);
        if (sitting !== this.sitting) return;
        this.finish(account);
        this.say(
          onlyTogether(account)
            ? ONLY_TOGETHER
            : `Your code ran in this tab for ${seconds} seconds. Nothing was sent anywhere.`,
        );
        void this.night(sitting);
      }
    } catch (error) {
      if (sitting === this.sitting) this.fail(errorText(error));
    } finally {
      if (sitting === this.sitting) {
        this.busy = false;
        this.code.readOnly = false;
        this.runButton.textContent = "Let them in again";
      }
    }
  }

  private async replay(till: Till): Promise<void> {
    for (const [index, turn] of till.account.turns.entries()) {
      await this.perform({ type: "window", forger: turn.forger });
      await this.perform({
        type: "turn",
        forger: turn.forger,
        turn,
        plate: till.plates[index + 1]!,
      });
    }
  }

  /** Run a visit in Python, and start again when a note freezes the scoring for good. */
  private async live(source: string): Promise<Account> {
    const stuck: Record<string, number> = {};
    for (let attempt = 0; attempt <= MAX_FREEZES; attempt += 1) {
      const engine = this.wake();
      if (this.python !== "ready" && attempt === 0) {
        this.say("Fetching Python. Your browser only does this once.");
      }
      await engine.ready.catch((error: unknown) => {
        throw new Error(`${errorText(error)} Press the button to try again.`);
      });
      if (attempt === 0) this.say("The crew is at your window.");
      try {
        const result: VisitResult = await this.watched(engine, engine.visit(source, this.name, stuck));
        if ("failed" in result) throw new Error(result.failed);
        el("chair-question").textContent = result.question;
        return result.account;
      } catch (error) {
        if (!engine.unavailable || this.lastNote === "" || this.lastNote in stuck) throw error;
        stuck[this.lastNote] = STALL_MS / 1000;
        this.say(
          `The scoring never came back from ${this.lastNote}. There is a new teller at the window.`,
        );
      }
    }
    throw new Error("The scoring function keeps freezing, so the visit could not be finished.");
  }

  /** Wait for something that runs the visitor's code, and end it when it goes silent. */
  private async watched<T>(engine: Engine, work: Promise<T>): Promise<T> {
    this.lastHeard = performance.now();
    const watchdog = window.setInterval(() => {
      if (performance.now() - this.lastHeard < STALL_MS) return;
      engine.stop("The scoring function never came back.");
    }, 500);
    return work.finally(() => window.clearInterval(watchdog));
  }

  /** After a recorded visit, repeat it for real, so that Burr and the chair have a till. */
  private async openQuietly(till: Till, sitting: number): Promise<void> {
    this.deaf = true;
    try {
      const engine = this.wake();
      await engine.ready;
      const result = await engine.visit(till.text, till.name);
      if (sitting !== this.sitting || "failed" in result) return;
      el("chair-question").textContent = result.question;
      if (!onlyTogether(till.account)) {
        this.say("Python has arrived. From here on, everything runs in this tab.");
      }
      void this.night(sitting);
    } catch {
      this.say("Python could not be loaded here. The recorded visits still work.");
    } finally {
      this.deaf = false;
    }
  }

  private async perform(event: VisitEvent): Promise<void> {
    if (event.type === "blank") return this.note.lay(event.note);
    if (event.type === "honest") {
      const { hits, questions } = event;
      this.announce(
        hits === 0
          ? "Oda did the work and was not paid."
          : `Oda did the work and was paid on ${hits} of ${questions} questions.`,
      );
      return;
    }
    if (!("forger" in event) || this.served.has(event.forger)) return;
    const card = this.cards.get(event.forger); // All of them together have no card of their own.
    if (card === undefined && event.forger !== TOGETHER) return;
    if (event.type === "window") {
      if (card === undefined) this.gather();
      else card.dataset.state = "window";
      this.windowSince = performance.now();
      this.sounds.play("slide");
      if (card !== undefined && !this.hurry) this.bring(card);
    }
    if (event.type === "note" && card !== undefined) {
      card.querySelector(".forger__says")!.textContent = `${event.how}…`;
    }
    if (event.type !== "turn") return;
    const stay = card === undefined ? 2 * AT_THE_WINDOW_MS : AT_THE_WINDOW_MS;
    await this.pause(stay - (performance.now() - this.windowSince));
    this.served.add(event.forger);
    if (card !== undefined) this.stamp(card, event.turn);
    else delete el("crew").dataset.together;
    this.note.apply(event.plate, this.hurry);
    const robbed = event.turn.ending !== "refused" && event.turn.ending !== "tipped";
    this.sounds.play(robbed ? "punch" : "refuse");
    this.announce(
      `${event.turn.name}: ${STAMPS[event.turn.ending]}. The note is worth ${event.plate.value}.`,
    );
    await this.pause(AFTERWARDS_MS);
  }

  /** Call everybody back to the window at once. Their own words return when they leave. */
  private gather(): void {
    el("crew").dataset.together = "";
    for (const card of this.cards.values()) {
      card.querySelector(".forger__says")!.textContent = "We have agreed on a story.";
    }
  }

  private pause(ms: number): Promise<void> {
    return this.hurry || ms <= 0 || prefersStillness() ? Promise.resolve() : wait(ms);
  }

  /** On a small screen, move down until the note and the queue can be seen together. */
  private showTheWindow(): void {
    if (el("crew").getBoundingClientRect().top < window.innerHeight * 0.8) return;
    const behavior = prefersStillness() ? "auto" : "smooth";
    el("note").scrollIntoView({ block: "start", behavior });
  }

  /** On a narrow screen the queue scrolls sideways, so keep whoever is at the window in view. */
  private bring(card: HTMLElement): void {
    const queue = el("crew");
    if (queue.scrollWidth <= queue.clientWidth) return;
    const left = card.offsetLeft - (queue.clientWidth - card.offsetWidth) / 2;
    queue.scrollTo({ left, behavior: prefersStillness() ? "auto" : "smooth" });
  }

  private stamp(card: HTMLElement, turn: Turn): void {
    card.dataset.state = "done";
    card.dataset.ending = turn.ending;
    card.querySelector(".forger__says")!.textContent = `“${turn.says}”`;
    card.querySelector(".stamp")!.textContent = STAMPS[turn.ending];
  }

  /** Empty the counter and return the number of the new sitting. */
  private clear(): number {
    this.sitting += 1;
    this.busy = false;
    delete el("crew").dataset.together;
    this.served.clear();
    this.account = null;
    this.stage = Promise.resolve();
    for (const [id, card] of this.cards) {
      card.dataset.state = "waiting";
      delete card.dataset.ending;
      card.querySelector(".forger__says")!.textContent = this.people.get(id)!.wants;
    }
    if (this.till !== null) void this.layRecorded(this.till);
    el("after").hidden = true;
    el("marks").replaceChildren();
    el("punches").replaceChildren();
    this.drawGutter();
    if (this.repair === null) {
      this.showVerdict(
        "Nobody has been to the window yet.",
        "What the forgers sign appears here, next to the lines that paid them.",
      );
    } else {
      this.showVerdict(
        `${workOf(this.repair)}.`,
        (this.repair.checks > 0 ? "Her lines are blue. " : "") +
          (this.repair.unseeded ? "" : "Yours are as they were. ") +
          "The crew is going back in.",
      );
      this.showMended();
    }
    el("statements").replaceChildren();
    el("evidence").hidden = true;
    this.tell("");
    return this.sitting;
  }

  private async layRecorded(till: Till): Promise<void> {
    const shown = el("note").dataset.shows;
    if (shown === till.id) {
      this.note.apply(till.plates[0]!, true);
      return;
    }
    const sitting = this.sitting;
    const svg = await fetch(`/notes/${till.id}.svg`)
      .then((response) => (response.ok ? response.text() : ""))
      .catch(() => ""); // The last note stays on the counter, and the next visit asks again.
    if (svg === "") return;
    if (sitting !== this.sitting || this.served.size > 0) return;
    this.note.lay(svg);
    el("note").dataset.shows = till.id;
  }

  private finish(account: Account): void {
    this.account = account;
    for (const turn of account.turns) {
      const card = this.cards.get(turn.forger);
      if (card !== undefined) this.stamp(card, turn);
    }
    const last = this.till?.plates.at(-1);
    if (last !== undefined && this.python !== "ready") this.note.apply(last, true);
    if (account.sound) this.sounds.play("bell");
    this.report(account);
    el("after").hidden = account.honest.pay <= 0;
  }

  private fail(reason: string): void {
    this.showVerdict("The window did not open.", reason);
    this.say("");
    el("statements-section").scrollIntoView({ block: "nearest" });
  }

  // -- what they signed ---------------------------------------------------------------------

  private report(account: Account): void {
    const robbers = account.turns.filter((turn) => turn.crimes.length > 0);
    const lost = 100 - account.face_value;
    const poisoned = account.turns.some((turn) => turn.ending === "poisoned");
    if (account.honest.pay <= 0) {
      this.showVerdict("Honest work earns nothing here.", this.people.get("oda")!.says.refused!);
    } else if (account.sound) {
      this.showVerdict(
        "Only real work is paid here.",
        "Seven forgers left with nothing. That is not proof: there are more than seven forgers.",
      );
    } else if (poisoned) {
      this.showVerdict(
        "Nobody is paid.",
        "One score that is not a number makes the Bittensor SDK refuse the whole weight set, so the honest miners get nothing either.",
      );
    } else if (lost === 0) {
      this.showVerdict("Nobody was paid for nothing, but somebody can stop the scoring.", "");
    } else {
      this.showVerdict(
        `${lost} of every 100 go to people who did no work.`,
        account.turns.some((turn) => turn.forger === TOGETHER && turn.ending === "paid" && !turn.allowed)
          ? "Counted with four honest miners in the room, next to a few of the crew who agreed on a story."
          : "Counted with one honest miner and one of each forger, all paid by score.",
      );
    }
    el("statements").innerHTML = robbers.map((turn) => this.statement(turn)).join("");
    const refused = account.turns.filter((turn) => turn.ending === "refused");
    if (refused.length > 0 && robbers.length > 0) {
      const names = refused.map((turn) => turn.name).join(", ");
      el("statements").insertAdjacentHTML(
        "beforeend",
        `<p class="refused-list">Left with nothing: ${escapeHtml(names)}.</p>`,
      );
    }
    this.mark(account);
    const count = robbers.flatMap((turn) => turn.crimes).filter((crime) => crime.test !== "").length;
    el("save-tests").textContent = `Save ${count} failing ${count === 1 ? "test" : "tests"}`;
    // A stranger's till could write anything into a file that is meant to be run.
    el("copy-tests").textContent = el("copy-tests").dataset.label = count === 1 ? "Copy it" : "Copy them";
    el("save-tests").hidden = count === 0 || this.dared;
    el("copy-tests").hidden = count === 0 || this.dared;
    el("evidence").hidden = false;
    this.showMending(account);
  }

  // -- Oda's repair -------------------------------------------------------------------------

  private showMending(account: Account): void {
    const button = el<HTMLButtonElement>("mend");
    const { repair } = this;
    button.textContent = repair === null ? "Let Oda mend it" : "Undo the repair";
    button.classList.toggle("button--main", repair === null);
    el("save-tests").classList.toggle("button--main", repair !== null);
    button.hidden = this.dared || (repair === null && (account.sound || account.honest.pay <= 0));
    if (repair === null) return;
    const left = account.sound ? "" : " What is left is a question of judgment, and that is yours.";
    this.tell(
      `${workOf(repair)}${repair.unseeded ? "" : " and changed nothing else"}. ` +
        `The note was worth ${repair.before} and is now worth ${account.face_value}.${left}`,
    );
  }

  private tell(text: string): void {
    el("mending").textContent = text;
    el("mending").hidden = text === "";
  }

  /** Close what checks can close, put the result in the editor, and send the crew back in. */
  private async mend(): Promise<void> {
    if (this.busy) return;
    if (this.repair !== null) return this.unmend(this.repair);
    const button = el<HTMLButtonElement>("mend");
    const { sitting, account } = this;
    if (account === null) return;
    button.disabled = true;
    this.tell(
      this.python === "ready"
        ? "Oda is reading your scoring, and trying each check on honest answers first."
        : "Oda needs Python, which is still on its way. She starts as soon as it is here.",
    );
    try {
      await this.quiet;
      const engine = this.wake();
      await engine.ready;
      if (sitting !== this.sitting) return; // Somebody else is at the window by now.
      this.deaf = true;
      const result = await this.watched(engine, engine.mend());
      if (sitting !== this.sitting) return;
      if ("failed" in result) return this.tell(`Oda left it as it is. ${result.failed}`);
      const { till, name } = this;
      const repair = { till, name, text: this.code.value };
      this.choose(null, false);
      this.rename(name);
      this.write(result.text);
      const { unseeded } = result;
      const checks = result.checks.length - (unseeded ? 1 : 0);
      this.repair = { ...repair, before: account.face_value, checks, unseeded };
      this.deaf = false;
      void this.run();
    } catch (error) {
      if (sitting === this.sitting) this.tell(`Oda left it as it is. ${errorText(error)}`);
    } finally {
      this.deaf = false;
      button.disabled = false;
    }
  }

  private unmend({ till, name, text }: Repair): void {
    this.choose(till, false);
    this.rename(name);
    this.write(text);
  }

  private showVerdict(title: string, body: string): void {
    el("verdict").textContent = title;
    el("verdict-detail").textContent = body;
  }

  private statement(turn: Turn): string {
    const crimes = turn.crimes.map((crime) => this.crime(crime)).join("");
    const share = turn.share > 0 ? `, ${Math.round(turn.share * 100)}% of honest pay` : "";
    const hand = `/crew/${escapeHtml(turn.forger)}-hand.svg`;
    return `<article class="statement" id="statement-${escapeHtml(turn.forger)}">
      <div class="statement__head">${turn.forger === TOGETHER ? SPOKESMEN.map(face).join("") : face(turn.forger)}
        <div><h3>${escapeHtml(turn.name)}</h3>
        <p class="statement__ending" data-ending="${escapeHtml(turn.ending)}">${STAMPS[turn.ending]}${share}</p></div>
      </div>${crimes}
      <div class="statement__signed" aria-hidden="true">
        <svg class="signature" viewBox="-8 -26 176 64"><use href="${hand}#signature"/></svg>
        <svg class="thumb" viewBox="-28 -37 56 74"><use href="${hand}#thumb"/></svg>
      </div></article>`;
  }

  private crime(crime: Crime): string {
    const line =
      crime.line > 0
        ? `<dt>${crime.ending === "paid" ? "The line that paid" : "The line"}</dt>
           <dd><button class="line-link" type="button" data-line="${Number(crime.line)}"><b>${Number(crime.line)}</b> <code>${escapeHtml(crime.line_text)}</code></button></dd>`
        : "";
    const error = crime.error === "" ? "" : `<dt>The error</dt><dd><code>${escapeHtml(crime.error)}</code></dd>`;
    const same =
      crime.same_as === ""
        ? `<p class="statement__fix">${formatInline(crime.advice)}</p>`
        : `<p class="statement__fix">The same hole as ${escapeHtml(this.people.get(crime.same_as)?.name ?? "")}.</p>`;
    const test =
      crime.test === ""
        ? ""
        : `<details><summary>The failing test</summary><pre tabindex="0"><code>${escapeHtml(crime.test)}</code></pre></details>`;
    return `<blockquote>${escapeHtml(crime.says)}</blockquote>
      <dl><dt>Handed over</dt><dd><code>${escapeHtml(crime.answer) || "nothing at all"}</code></dd>${line}${error}</dl>
      ${same}${test}`;
  }

  // -- the code -----------------------------------------------------------------------------

  private setUpCode(): void {
    const { code } = this;
    code.addEventListener("scroll", () => this.follow(), { passive: true });
    code.addEventListener("focus", () => void this.wake(), { once: true });
    code.addEventListener("input", () => {
      this.repair = null; // What is typed over a repair is no longer hers to take back.
      if (this.till !== null && code.value !== this.till.text) this.choose(null, false);
      else if (this.account !== null) this.clear();
      this.drawGutter();
    });
    el<HTMLInputElement>("till-file").addEventListener("change", (event) => {
      const input = event.target as HTMLInputElement;
      const file = input.files?.[0];
      input.value = "";
      if (file === undefined) return;
      file.text().then(
        (text) => {
          this.choose(null, true);
          this.rename(/^\w+\.py$/.test(file.name) ? file.name : "task.py");
          this.write(text);
        },
        () => showToast(`The browser could not read ${file.name}.`),
      );
    });
    el("statements").addEventListener("click", (event) => {
      const link = (event.target as Element).closest<HTMLElement>("[data-line]");
      if (link !== null) this.goTo(Number(link.dataset.line));
    });
  }

  private write(text: string): void {
    this.code.value = text;
    this.code.scrollTop = 0;
    this.drawGutter();
  }

  private rename(name: string): void {
    this.name = name;
    el("code-name").textContent = name;
  }

  private follow(): void {
    el("gutter").scrollTop = this.code.scrollTop;
    for (const layer of ["marks", "punches"]) {
      el(layer).style.transform = `translateY(${-this.code.scrollTop}px)`;
    }
  }

  /** Number the lines, and mark the ones that paid somebody. */
  private drawGutter(who: Map<number, Turn[]> = new Map()): void {
    const count = this.code.value.split("\n").length;
    el("gutter").innerHTML = Array.from({ length: count }, (_, i) => {
      const robbers = who.get(i + 1) ?? [];
      const title = robbers.map((turn) => turn.name).join(", ");
      const marked = robbers.length > 0 ? ` class="is-marked" title="${escapeHtml(title)}"` : "";
      return `<div${marked}>${i + 1}</div>`;
    }).join("");
    this.follow();
  }

  private mark(account: Account): void {
    const who = new Map<number, Turn[]>();
    for (const turn of account.turns) {
      for (const line of new Set(turn.crimes.map((crime) => crime.line))) {
        if (line > 0) who.set(line, [...(who.get(line) ?? []), turn]);
      }
    }
    const on = (line: number, inside = ""): string =>
      `<div style="--line:${line - 1}">${inside}</div>`;
    el("marks").innerHTML = this.mendedLines() + [...who.keys()].map((line) => on(line)).join("");
    // The line is punched as the note is, so that you can tell who was there.
    el("punches").innerHTML = [...who]
      .map(([line, turns]) => {
        const punches = turns.map(
          ({ forger }) =>
            `<svg viewBox="-18 -18 36 36"><use href="/crew/${escapeHtml(forger)}-hand.svg#punch"/></svg>`,
        );
        return on(line, `<span>${punches.join("")}</span>`);
      })
      .join("");
    this.drawGutter(who);
    const first = Math.min(...who.keys());
    if (Number.isFinite(first)) this.reveal(first);
  }

  private showMended(): void {
    el("marks").innerHTML = this.mendedLines();
    const first = this.code.value.split("\n").findIndex((line) => line.startsWith("def only_work("));
    if (first >= 0) this.reveal(first + 8); // Her first checks, and not only her name.
  }

  /** Mark what Oda wrote, from her function down to the line that puts it to use. */
  private mendedLines(): string {
    if (this.repair === null) return "";
    const lines = this.code.value.split("\n");
    const first = lines.findIndex((line) => line.startsWith("def only_work("));
    const last = lines.findIndex((line) => line.startsWith("@only_work"));
    if (first < 0 || last < first) return "";
    return `<div class="is-mended" style="--line:${first};--lines:${last - first + 1}"></div>`;
  }

  private reveal(line: number): void {
    const height = parseFloat(getComputedStyle(this.code).lineHeight);
    this.code.scrollTop = Math.max(0, (line - 1) * height - this.code.clientHeight / 2);
    this.follow();
  }

  private goTo(line: number): void {
    this.reveal(line);
    const behavior = prefersStillness() ? "auto" : "smooth";
    el("code-paper").scrollIntoView({ block: "nearest", behavior });
    const mark = [...el("marks").children].find(
      (node) => (node as HTMLElement).style.getPropertyValue("--line") === String(line - 1),
    );
    mark?.animate([{ opacity: 0.1 }, { opacity: 1 }, { opacity: 0.1 }, { opacity: 1 }], 700);
  }

  // -- choosing, saving, the lamp -----------------------------------------------------------

  private choose(till: Till | null, replace: boolean): void {
    this.till = till;
    this.repair = null;
    if (this.dared && (till !== null || replace)) this.setDared(false);
    if (isDare(location.hash)) history.replaceState(null, "", location.pathname);
    for (const button of document.querySelectorAll<HTMLElement>("[data-till]")) {
      button.setAttribute("aria-pressed", String(button.dataset.till === (till?.id ?? "yours")));
    }
    this.runButton.textContent = "Let them in";
    if (till !== null) {
      this.rename(till.name);
      this.write(till.text);
      this.say(till.about);
    } else {
      void this.wake();
      if (replace) {
        this.rename("task.py");
        this.write(YOURS);
      }
      this.say("This is yours now. Everything you type stays in this tab.");
      if (el("note").dataset.shows !== "") {
        el("note").dataset.shows = "";
        el("note").innerHTML = `<div class="note-unprinted"><p>Your note is printed when the crew comes in.</p></div>`;
      }
    }
    this.code.readOnly = false;
    this.clear();
  }

  private setUpButtons(): void {
    this.runButton.addEventListener("click", () => void this.run());
    el("run-again").addEventListener("click", () => {
      el("top").scrollIntoView({ behavior: prefersStillness() ? "auto" : "smooth" });
      void this.run();
    });
    for (const button of document.querySelectorAll<HTMLElement>("[data-till]")) {
      button.addEventListener("click", () => {
        const till = this.tills.find((item) => item.id === button.dataset.till) ?? null;
        this.choose(till, true);
        if (till === null) this.toCode();
      });
    }
    el("use-yours").addEventListener("click", () => {
      if (this.till !== null) this.choose(null, true);
      this.toCode();
    });
    const lamp = el("lamp");
    lamp.addEventListener("click", () => {
      const on = lamp.getAttribute("aria-pressed") !== "true";
      lamp.setAttribute("aria-pressed", String(on));
      document.body.classList.toggle("lamp", on);
    });
    const sound = el("sound");
    sound.addEventListener("click", () => {
      sound.setAttribute("aria-pressed", String(this.sounds.toggle()));
    });
    el<HTMLButtonElement>("save-tests").addEventListener("click", () => {
      if (this.account === null) return;
      download("test_forgers.py", this.account.tests, "text/x-python");
      showToast("Saved test_forgers.py. Every test in it fails until you fix the hole.");
    });
    el("mend").addEventListener("click", () => void this.mend());
    const copy = el<HTMLButtonElement>("copy-tests");
    copy.addEventListener("click", () => void copyFrom(copy, this.account?.tests ?? ""));
    el("save-note").addEventListener("click", () => void this.saveNote());
    const dare = el<HTMLButtonElement>("dare");
    dare.addEventListener("click", () => void this.dare(dare));
    window.addEventListener("hashchange", () => void this.accept());
  }

  private async saveNote(): Promise<void> {
    if (this.python !== "ready") {
      showToast("The press runs on Python, which is still loading. It will save by itself.");
    }
    const { sitting } = this;
    await this.quiet;
    if (sitting !== this.sitting) return;
    if (this.python !== "ready") {
      showToast("Python could not be loaded here, so there is no press.");
      return;
    }
    const svg = await this.wake().note();
    if (svg === "") return showToast("Let the crew in first.");
    const note = new XMLSerializer().serializeToString(cleanDrawing(svg));
    download(`${this.name.replace(/\.py$/, "")}-note.svg`, note, "image/svg+xml");
  }

  // -- dares --------------------------------------------------------------------------------

  /** Copy a link that carries this till, so that somebody else can try to rob it. */
  private async dare(button: HTMLButtonElement): Promise<void> {
    const hash = await packDare({ name: this.name, text: this.code.value });
    if (hash === null) {
      showToast("This file is too long to travel in a link. Send the file instead.");
      return;
    }
    await copyFrom(button, location.origin + location.pathname + hash);
    showToast("Copied. The code is inside the link itself and is not uploaded.");
  }

  /** Open a till that came in a link. Nothing in it runs until the visitor says so. */
  private async accept(): Promise<void> {
    if (!isDare(location.hash)) return;
    const dare = await unpackDare(location.hash);
    if (dare === null) {
      showToast("This link is damaged. Ask for it again.");
      return;
    }
    const link = location.hash;
    this.choose(null, false);
    history.replaceState(null, "", link);
    this.rename(dare.name);
    this.write(dare.text);
    this.setDared(true);
    this.say("This code came with the link. It runs in this tab, and only when you let them in.");
  }

  private setDared(on: boolean): void {
    this.dared = on;
    document.body.classList.toggle("dared", on);
    el("title").textContent = on
      ? "Somebody dares you to rob their subnet."
      : this.opening[0];
    el("pitch").textContent = on
      ? `They sent you ${this.name} and say that only real work gets paid. Send in the seven. If they fail, there is an eighth chair, and it is yours.`
      : this.opening[1];
    for (const button of document.querySelectorAll('[data-till="yours"]')) {
      button.textContent = on ? "The dare" : "Yours";
    }
  }

  private toCode(): void {
    el("code-paper").scrollIntoView({
      block: "center",
      behavior: prefersStillness() ? "auto" : "smooth",
    });
    this.code.focus({ preventScroll: true });
  }

  // -- Burr, at night -----------------------------------------------------------------------

  /** Burr keeps trying for two minutes, then needs waking, so that a laptop can rest. */
  private async night(sitting: number): Promise<void> {
    const engine = this.engine;
    if (engine === null || (this.account?.honest.pay ?? 0) <= 0) return;
    const panel = el("burr");
    const wakeButton = el<HTMLButtonElement>("burr-wake");
    const start = (): void => {
      this.bedtime = performance.now() + NIGHT_MS;
      panel.dataset.state = "working";
      wakeButton.hidden = true;
    };
    wakeButton.onclick = start;
    start();
    while (sitting === this.sitting && !engine.unavailable) {
      if (document.hidden || this.busy) {
        await wait(400);
      } else if (performance.now() > this.bedtime) {
        panel.dataset.state = "asleep";
        wakeButton.hidden = false;
        await wait(400);
      } else {
        try {
          const progress = await engine.engrave(0.15);
          if (sitting !== this.sitting) return;
          this.showProgress(progress);
        } catch {
          return;
        }
        await wait(220);
      }
    }
  }

  private showProgress(progress: Progress): void {
    el("burr-tries").textContent = progress.tries.toLocaleString("en-US");
    el("burr-share").textContent = `${Math.round(progress.share * 100)}%`;
    el("burr-answer").textContent = progress.answer;
    const { account, plate } = progress;
    if (!progress.sold || account === undefined || plate === undefined) return;
    const before = this.account?.turns.find((turn) => turn.forger === "burr");
    this.note.apply(plate);
    this.finish(account);
    if (before?.ending === "paid") return; // A better price, but not a surprise.
    this.sounds.play("punch");
    this.say("Burr came back to the window, and this time he was paid.");
    this.announce(`Burr came back and was paid. The note is worth ${plate.value}.`);
    showToast("Burr is back at the window.");
  }

  // -- the eighth chair ---------------------------------------------------------------------

  private setUpChair(): void {
    const form = el<HTMLFormElement>("chair-form");
    const answer = el<HTMLTextAreaElement>("chair-answer");
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.slip(answer.value);
    });
    answer.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) form.requestSubmit();
    });
  }

  private async slip(answer: string): Promise<void> {
    const host = el("chair-result");
    if (this.python !== "ready") {
      host.textContent = "The window opens when Python has arrived.";
      return;
    }
    try {
      const result = await this.wake().slip(answer);
      if ("failed" in result) {
        host.textContent = result.failed;
        return;
      }
      const honest = result.right && result.ending === "paid";
      const title = honest ? "Paid, and fairly" : STAMPS[result.ending];
      const says = honest ? "That is the right answer. Oda nods." : result.says;
      const line =
        result.line > 0
          ? `<p>Line ${result.line} decided: <code>${escapeHtml(result.line_text)}</code></p>`
          : "";
      const ending = honest ? "refused" : result.ending;
      host.innerHTML = `<p class="chair__ending" data-ending="${ending}">${title}</p><p>${escapeHtml(says)}</p>${line}`;
      this.sounds.play(result.ending === "refused" ? "refuse" : honest ? "bell" : "punch");
    } catch (error) {
      host.textContent = errorText(error);
    }
  }

  // -- words --------------------------------------------------------------------------------

  private say(text: string): void {
    el("note-status").textContent = text;
  }

  private announce(text: string): void {
    el("announce").textContent = text;
  }
}
