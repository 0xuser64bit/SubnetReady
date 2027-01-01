/** Every rule, with its source. */
import { el } from "./dom";
import { countSeverities, escapeHtml, formatInline, SEVERITIES, sevPill } from "./format";
import type { RulesCatalog } from "./types";

export function setUpRulebook(catalog: RulesCatalog): void {
  const filtersHost = el("rule-filters");
  const list = el("rule-list");
  const counts = countSeverities(catalog.rules);

  const filterDefs = [
    { id: "all", label: "All", count: catalog.rules.length },
    ...SEVERITIES.filter((severity) => counts[severity] > 0).map((severity) => ({
      id: severity,
      label: severity.charAt(0).toUpperCase() + severity.slice(1),
      count: counts[severity],
    })),
  ];

  filtersHost.innerHTML = filterDefs
    .map(
      (filter, index) =>
        `<button class="chip${index === 0 ? " is-active" : ""}" type="button" data-filter="${filter.id}" aria-pressed="${index === 0}">${filter.label} <span class="chip__count">${filter.count}</span></button>`,
    )
    .join("");

  const status = document.createElement("p");
  status.className = "sr-only";
  status.setAttribute("aria-live", "polite");
  filtersHost.insertAdjacentElement("afterend", status);

  list.innerHTML = catalog.rules
    .map((rule) => {
      const tags = rule.tags.map((tag) => escapeHtml(tag)).join(", ");
      return `<article class="rule" data-severity="${rule.severity}">
        <div class="rule__body">
          <div class="rule__head">
            <h3>${escapeHtml(rule.title)}</h3>
            ${sevPill(rule.severity)}
          </div>
          <p class="rule__msg">${formatInline(rule.message)}</p>
          <p class="rule__fix"><span class="rule__fix-label">v11 fix</span><span>${formatInline(rule.replacement)}</span></p>
          <details class="rule__example"><summary>Example it catches</summary><pre><code>${escapeHtml(rule.example)}</code></pre></details>
        </div>
        <div class="rule__side">
          <code class="rule__id">${escapeHtml(rule.id)}</code>
          <span class="rule__tags">${tags}</span>
          <a class="rule__src" href="${escapeHtml(rule.source)}" target="_blank" rel="noopener">Docs<span class="sr-only"> for ${escapeHtml(rule.title)} (opens in a new tab)</span></a>
        </div>
      </article>`;
    })
    .join("");

  const applyFilter = (filter: string): void => {
    let shown = 0;
    for (const ruleEl of list.querySelectorAll<HTMLElement>(".rule")) {
      const match = filter === "all" || ruleEl.dataset.severity === filter;
      ruleEl.hidden = !match;
      if (match) shown += 1;
    }
    for (const button of filtersHost.querySelectorAll<HTMLButtonElement>("[data-filter]")) {
      const active = button.dataset.filter === filter;
      button.classList.toggle("is-active", active);
      button.setAttribute("aria-pressed", String(active));
    }
    status.textContent =
      filter === "all" ? `Showing all ${shown} rules` : `Showing ${shown} ${filter} rules`;
  };

  filtersHost.addEventListener("click", (event) => {
    const target = event.target instanceof Element ? event.target.closest<HTMLButtonElement>("[data-filter]") : null;
    if (target === null) return;
    applyFilter(target.dataset.filter ?? "all");
  });
}
