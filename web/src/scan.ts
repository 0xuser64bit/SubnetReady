import type { Finding, Rule, RulesCatalog, Severity } from "./types";

const RANK: Record<Severity, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  low: 3,
};

export interface ScanOutcome {
  findings: Finding[];
  lines: number;
}

// Mirror of the pure Python rule engine, driven by the same rules.json catalog.
// Only control flow is duplicated; rule text never is.
export function scanCode(catalog: RulesCatalog, text: string): ScanOutcome {
  const lines = text.length === 0 ? 0 : text.split(/\r?\n/).length;
  const compiled = catalog.rules.map((rule, index) => ({
    rule,
    index,
    regex: new RegExp(rule.pattern),
  }));

  const findings: Finding[] = [];
  for (const { rule, index, regex } of compiled) {
    for (const [lineIndex, line] of text.split(/\r?\n/).entries()) {
      const match = regex.exec(line);
      if (match === null) continue;
      findings.push({
        rule,
        ruleIndex: index,
        line: lineIndex + 1,
        column: match.index + 1,
        matched: match[0],
      });
    }
  }

  findings.sort((a, b) => {
    const severity = RANK[a.rule.severity] - RANK[b.rule.severity];
    if (severity !== 0) return severity;
    if (a.ruleIndex !== b.ruleIndex) return a.ruleIndex - b.ruleIndex;
    if (a.line !== b.line) return a.line - b.line;
    return a.column - b.column;
  });

  return { findings, lines };
}

export function countBySeverity(rules: Rule[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const rule of rules) counts[rule.severity] += 1;
  return counts;
}
