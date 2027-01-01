import "./styles.css";
import { loadAuthSpec, loadCrew, loadRules, loadSamples, loadTills } from "./catalog";
import { setUpChain } from "./chain";
import { Counter } from "./counter";
import { copyFrom, el } from "./dom";
import { whenLoaded } from "./early";
import { Engine } from "./engine";
import { setUpLetters } from "./letters";
import { setUpLookup } from "./lookup";
import { setUpRulebook } from "./rulebook";
import { setUpScan } from "./scan";
import { setUpSignature } from "./signature";
import type { AuthSpec, Person, RulesCatalog, Sample } from "./types";
import { setUpVernon } from "./vernon";

/** Tabs that follow the arrow keys, as the ARIA pattern asks. `opened` hears each change. */
function setUpTabs(opened: (name: string) => void): void {
  const tabs = [...document.querySelectorAll<HTMLButtonElement>("[role='tab']")];
  const open = (chosen: HTMLButtonElement, focus: boolean): void => {
    for (const tab of tabs) {
      const active = tab === chosen;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      el(tab.getAttribute("aria-controls")!).hidden = !active;
    }
    if (focus) chosen.focus();
    opened(chosen.id);
  };
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => open(tab, false));
    tab.addEventListener("keydown", (event) => {
      const next = { ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: -1 }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      open(tabs.at(next % tabs.length)!, true);
    });
  });
}

/** Fetch Python while nobody is waiting, unless the visitor is saving data. */
function soon(start: () => void): void {
  const connection = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
  if (connection?.saveData === true) return;
  if ("requestIdleCallback" in window) window.requestIdleCallback(start, { timeout: 3000 });
  else setTimeout(start, 1200);
}

function setUpCounter(): void {
  const files = {
    buttons: "#top button, #run-again",
    load: () => Promise.all([loadTills(), loadCrew()]),
    say: (text: string) => (el("note-status").textContent = text),
    waiting: "One moment. The window is opening.",
    failed: "The window did not open.",
  };
  void whenLoaded(files, ([tills, crew]) => {
    const counter = new Counter(tills, crew);
    soon(() => void counter.wake());
    return counter.opened;
  });
}

function setUpTools(): void {
  const files = {
    buttons: "#others button:not([data-copy])",
    load: () => Promise.all([loadRules(), loadSamples(), loadAuthSpec(), loadCrew()]),
    say: (text: string) => (el("scan-summary").textContent = text),
    waiting: "One moment. The rules are on their way.",
    failed: "The rules did not arrive.",
  };
  void whenLoaded(files, startTools);
}

function startTools([rules, samples, spec, crew]: [RulesCatalog, Sample[], AuthSpec, Person[]]): void {
  const say = setUpVernon(crew);
  // A second Python, because the first one may be stuck in a visitor's own loop.
  let engine: Engine | null = null;
  const wake = (): Engine => {
    if (engine === null || engine.unavailable) engine = new Engine();
    return engine;
  };
  const scanSays = setUpScan(rules, samples, wake, say);
  setUpRulebook(rules);
  setUpSignature(spec);
  setUpLetters();
  const lookUp = setUpLookup(wake, say);
  let first = true;
  setUpTabs((tab) => {
    if (tab === "tab-scan") say(scanSays());
    if (tab === "tab-auth") say("signed");
    if (tab === "tab-lookup" && first) lookUp();
    first &&= tab !== "tab-lookup";
  });
}

for (const button of document.querySelectorAll<HTMLButtonElement>("[data-copy]")) {
  button.addEventListener("click", () => void copyFrom(button, button.dataset.copy ?? ""));
}
setUpChain();
setUpCounter();
setUpTools();
