import { escapeHtml } from "./format";
import type { Person, RulesCatalog, Till } from "./types";

/** Values for the `{{name}}` slots in index.html, so the page is complete before any script. */
export function pageSlots(
  catalog: RulesCatalog,
  tills: Till[],
  crew: Person[],
  note: string,
): Record<string, string> {
  const symbols = Object.values(catalog.surface).reduce((sum, count) => sum + count, 0);
  const forgers = crew.filter((person) => !["you", "oda"].includes(person.id));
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
            <h3>${escapeHtml(person.name)}</h3>
            <p class="forger__trade">${escapeHtml(person.trade)}</p>
            <p class="forger__says">${escapeHtml(person.wants)}</p>
          </li>`,
      )
      .join("\n          "),
    ruleCount: String(catalog.rules.length),
    symbolCount: symbols.toLocaleString("en-US"),
    sdk: escapeHtml(catalog.sdk_version),
  };
}
