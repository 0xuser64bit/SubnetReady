/** Made-up names: whether one symbol, variable or command exists. */
import { el, errorText } from "./dom";
import type { Engine } from "./engine";
import { escapeHtml } from "./format";
import type { Say } from "./vernon";
import type { Explanation } from "./types";

export function setUpLookup(engine: () => Engine, say: Say): () => void {
  const form = el<HTMLFormElement>("lookup-form");
  const input = el<HTMLInputElement>("lookup-input");
  const host = el("lookup-result");
  const verdicts = { current: "In v11", removed: "Gone in v11", unknown: "Does not exist" };
  const labels: Record<string, string> = {
    symbol: "Use it as",
    signature: "Signature",
    params: "Arguments",
    replacement: "Replacement",
    did_you_mean: "Did you mean",
    members: "Members",
    options: "Options",
    commands: "Commands",
  };
  let ticket = 0;

  const render = (answer: Explanation): void => {
    say(answer.status === "current" ? "exists" : answer.status);
    const rows = Object.entries(labels)
      .filter(([key]) => answer[key] !== null && answer[key] !== undefined && answer[key] !== "")
      .map(([key, label]) => {
        const value = answer[key];
        const text = Array.isArray(value) ? value.join("  ") : String(value);
        return `<div><dt>${label}</dt><dd><code>${escapeHtml(text.replace(/`/g, ""))}</code></dd></div>`;
      });
    const tone = { current: "ok", removed: "gold", unknown: "bad" }[answer.status];
    host.innerHTML = `<div class="lookup__head"><code>${escapeHtml(answer.query)}</code><span class="badge badge--${tone}">${verdicts[answer.status]}</span></div>${rows.length > 0 ? `<dl class="lookup__rows">${rows.join("")}</dl>` : ""}`;
  };

  const run = async (): Promise<void> => {
    const query = input.value.trim();
    if (query === "") return;
    const mine = (ticket += 1);
    try {
      const answer = await engine().explain(query);
      if (mine === ticket) render(answer);
    } catch (error) {
      if (mine === ticket) host.textContent = `${errorText(error)} Reload the page, or use the CLI.`;
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    void run();
  });
  for (const chip of document.querySelectorAll<HTMLButtonElement>("[data-symbol]")) {
    chip.addEventListener("click", () => {
      input.value = chip.dataset.symbol ?? "";
      void run();
    });
  }
  // The first answer is fetched when somebody opens the panel, not before.
  return () => void run();
}
