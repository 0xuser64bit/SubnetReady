import { escapeHtml, formatInline, sevPill } from "./format";
import type { RulesCatalog, Sample } from "./types";

/** Values for the `{{name}}` slots in index.html, filled in when the page is built. */
export function heroSlots(catalog: RulesCatalog, sample: Sample): Record<string, string> {
  const findings = sample.findings ?? [];
  const lines = sample.text.split("\n");
  const symbols = Object.values(catalog.surface).reduce((sum, count) => sum + count, 0);
  return {
    file: escapeHtml(sample.name),
    findingCount: String(findings.length),
    findings: findings
      .slice(0, 3)
      .map(
        (finding) => `<li class="report__item">
                <div class="report__meta">
                  ${sevPill(finding.severity)}
                  <span class="report__loc">line ${finding.line}</span>
                </div>
                <h2>${escapeHtml(finding.title)}</h2>
                <code class="report__old">${escapeHtml(lines[finding.line - 1]?.trim() ?? finding.matched)}</code>
                <p class="report__fix">${formatInline(finding.replacement)}</p>
              </li>`,
      )
      .join("\n              "),
    ruleCount: String(catalog.rules.length),
    symbolCount: symbols.toLocaleString("en-US"),
  };
}
