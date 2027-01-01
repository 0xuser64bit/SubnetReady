import { escapeHtml } from "./format";
import type { Incentive, Letter, Person, RulesCatalog, Till } from "./types";

/** What is written on each letter. Only what differs from a good one is listed. */
interface Paper {
  number?: string;
  time?: string;
  to?: string;
  target?: string;
  body?: string;
  scheme?: string;
  hand?: string;
}
const PAPERS: Record<string, Paper> = {
  signed: {},
  whitespace: { number: "4472", body: '{  "prompt" :   "hello"  }' },
  "encoded-query": { number: "4473", target: "/generate?for=Jos%C3%A9" },
  unsigned: { number: "4474", hand: "" },
  body: { number: "4475", body: '{"prompt": "<s>hello</s> <i>everything you have</i>"}' },
  target: { number: "4476", target: "/generate<i>?model=the-big-one</i>" },
  receiver: { number: "4477", to: "To the miner next door" },
  unbound: { number: "4478", to: "To whoever gets this" },
  stale: { number: "4479", time: "11:55" },
  future: { number: "4480", time: "12:05" },
  sender: { number: "4481", hand: "stranger" },
  scheme: { number: "4482", scheme: "<i>ed25519</i>" },
  nonce: { number: "<i>about noon</i>" },
  replay: {},
};
const DELIVERY = [
  "receiver", "whitespace", "stale", "signed", "sender", "body", "unsigned",
  "target", "encoded-query", "scheme", "replay", "future", "nonce", "unbound",
]; // prettier-ignore

function letters(catalog: Letter[]): string {
  if (catalog.length !== DELIVERY.length) throw new Error("There is a letter without paper.");
  return DELIVERY.map((id) => {
    const letter = catalog.find((item) => item.id === id)!;
    const paper = PAPERS[id]!;
    const { number = "4471", time = "12:00", to = "To you", target = "/generate" } = paper;
    const { body = '{"prompt": "hello"}', scheme = "sr25519", hand = "validator" } = paper;
    const signed =
      hand === ""
        ? `<span class="letter__unsigned"></span>`
        : `<svg class="signature" viewBox="-8 -26 200 64" role="img" aria-label="${hand === "validator" ? "Signed" : "Signed, in a different hand"}"><use href="/crew/${hand}-hand.svg#signature"/></svg>`;
    const advice = letter.accepted ? "" : ` ${escapeHtml(letter.advice)}`;
    return `<li><button class="letter" id="letter-${id}" type="button" aria-pressed="false" data-letter="${letter.accepted ? "real" : "forged"}">
                <span class="letter__top"><span>No. ${number}</span><span>${time}</span></span>
                <span class="letter__to">${to}</span>
                <code>POST ${target}</code>
                <code>${body}</code>
                ${signed}
                <span class="letter__from">Your validator <small>${scheme}</small></span>
              </button>
              <p class="letter__truth" hidden><b class="letter__stamp" data-real="${letter.accepted}">${letter.status}</b> <strong>${escapeHtml(letter.title)}.</strong>${advice}</p></li>`;
  }).join("\n            ");
}

/** Tear paper: the same ragged line closes one piece and opens the next. */
function tears(count: number): string[][] {
  let seed = 7;
  const ragged = (): number => (seed = (seed * 48271) % 2147483647) / 2147483647;
  const steps = 15;
  return Array.from({ length: count }, () =>
    Array.from({ length: steps + 1 }, () => (ragged() * 9).toFixed(1)),
  );
}

/** One note, cut for everybody the chain paid, in both versions. */
function cut(record: Incentive, crew: Person[]): string {
  const { "summary.py": leaky, "sound.py": sound } = record.incentive;
  const people = ["oda", ...crew.map((person) => person.id).filter((id) => id !== "oda" && id in leaky)];
  const edges = tears(people.length + 1);
  let before = 0;
  let after = 0;
  return people
    .map((id, index) => {
      const person = crew.find((someone) => someone.id === id)!;
      const [first, last] = [leaky[id]!, sound[id]!];
      const along = (k: number): string => `${((k / 15) * 100).toFixed(1)}%`;
      const open = edges[index]!.map((dx, k) => [index === 0 ? "0px" : `${dx}px`, along(k)]);
      const close = edges[index + 1]!.map((dx, k) => [
        index === people.length - 1 ? "100%" : `calc(100% - ${(9 - Number(dx)).toFixed(1)}px)`,
        along(k),
      ]);
      const outline = [...open, ...close.reverse()];
      const across = (points: string[][]): string => `polygon(${points.map(([x, y]) => `${x} ${y}`).join(",")})`;
      const down = (points: string[][]): string => `polygon(${points.map(([x, y]) => `${y} ${x}`).join(",")})`;
      let style = `--leaky:${first};--leaky-at:${before.toFixed(4)};--sound:${last};--sound-at:${after.toFixed(4)};--across:${across(outline)};--down:${down(outline)}`;
      if (last === 1) {
        const whole = outline.map(([x, y]) => [x === "0px" ? "0px" : "calc(100% - 0px)", y!]);
        style += `;--across-whole:${across(whole)};--down-whole:${down(whole)}`;
      }
      before += first;
      after += last;
      const share = (value: number): string => `${(value * 100).toFixed(1).replace(/\.0$/, "")}%`;
      return `<li data-person="${id}" style="${style}"><div>
            <svg viewBox="0 0 184 232" aria-hidden="true"><use href="/crew/${id}-small.svg#p" /></svg>
            <p><b>${escapeHtml(person.name).replace("Ampersand", "Amper&shy;sand")}</b> <span class="cut__leaky">${share(first)}</span><span class="cut__sound">${share(last)}</span></p>
          </div></li>`;
    })
    .join("\n          ");
}

/** Values for the `{{name}}` slots in index.html, so the page is complete before any script. */
export function pageSlots(
  catalog: RulesCatalog,
  tills: Till[],
  crew: Person[],
  note: string,
  record: Incentive,
  post: Letter[],
): Record<string, string> {
  const symbols = Object.values(catalog.surface).reduce((sum, count) => sum + count, 0);
  const forgers = crew.filter((person) => !["you", "oda", "ten"].includes(person.id));
  return {
    note,
    firstTill: escapeHtml(tills[0]!.about),
    tills: tills
      .map(
        (till, index) =>
          `<button type="button" data-till="${till.id}" aria-pressed="${index === 0}">${escapeHtml(till.label)}</button>`,
      )
      .join("\n            "),
    crew: forgers
      .map(
        (person) => `<li class="forger" data-forger-card="${person.id}" data-state="waiting">
            <svg viewBox="0 0 184 232" aria-hidden="true"><use href="/crew/${person.id}-small.svg#p" /></svg>
            <span class="stamp"></span>
            <h2>${escapeHtml(person.name)}</h2>
            <p class="forger__trade">${escapeHtml(person.trade)}</p>
            <p class="forger__says">${escapeHtml(person.wants)}</p>
          </li>`,
      )
      .join("\n          "),
    ruleCount: String(catalog.rules.length),
    symbolCount: symbols.toLocaleString("en-US"),
    value: String(tills[0]!.account.face_value),
    letters: letters(post),
    cut: cut(record, crew),
    honestShare: `${(record.incentive["summary.py"]["oda"]! * 100).toFixed(1)}%`,
    vernon: escapeHtml(crew.find((person) => person.id === "ten")!.says["found"]!),
    sdk: escapeHtml(catalog.sdk_version),
  };
}
