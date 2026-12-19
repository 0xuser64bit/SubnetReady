import "./styles.css";
import { inspectAuth } from "./auth";
import { loadAuthSpec, loadRules } from "./catalog";
import { countBySeverity, scanCode } from "./scan";
import type { AuthInput, AuthSpec, Finding, RulesCatalog, Severity } from "./types";

const EXAMPLE = `import bittensor as bt

sub = bt.AsyncSubtensor()
bal = sub.get_balance("5F...")

# requirements.txt
# bittensor<11
`;

function el<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (node === null) throw new Error(`Missing element #${id}`);
  return node as T;
}

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => {
    const map: Record<string, string> = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return map[char] ?? char;
  });
}

function setupTabs(): void {
  const tabs = Array.from(document.querySelectorAll<HTMLButtonElement>(".rail__item"));
  const activate = (name: "scan" | "auth"): void => {
    for (const tab of tabs) {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      const panel = document.getElementById(`${name}-panel`);
      if (panel !== null) panel.hidden = !active;
    }
  };

  for (const tab of tabs) {
    tab.addEventListener("click", () => activate(tab.dataset.tab === "auth" ? "auth" : "scan"));
    tab.addEventListener("keydown", (event) => {
      if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
      event.preventDefault();
      const next = tab.dataset.tab === "scan" ? "auth" : "scan";
      activate(next);
      document.getElementById(`tab-${next}`)?.focus();
    });
  }
}

function renderFindings(host: HTMLElement, findings: Finding[]): void {
  if (findings.length === 0) {
    host.innerHTML = '<p class="empty">No v10-era patterns found. This text looks ready for v11.</p>';
    return;
  }

  host.innerHTML = findings
    .map((finding) => {
      const rule = finding.rule;
      return `<article class="finding finding--${rule.severity}">
        <div class="finding__top">
          <span class="finding__sev">${rule.severity}</span>
          <span class="finding__loc">line ${finding.line}:${finding.column}</span>
        </div>
        <p class="finding__title">${escapeHtml(rule.title)}</p>
        <code class="finding__match">${escapeHtml(finding.matched)}</code>
        <p class="finding__fix">${escapeHtml(rule.replacement)}</p>
        <a class="finding__src" href="${escapeHtml(rule.source)}" target="_blank" rel="noopener">documented fix ↗</a>
      </article>`;
    })
    .join("");
}

function renderLegend(host: HTMLElement, catalog: RulesCatalog): void {
  const counts = countBySeverity(catalog.rules);
  host.innerHTML = (["critical", "high", "medium", "low"] as Severity[])
    .map((severity) => `<span class="finding--${severity}">${counts[severity]} ${severity}</span>`)
    .join("");
}

function setupScan(catalog: RulesCatalog): void {
  const input = el<HTMLTextAreaElement>("code-input");
  const findings = el<HTMLElement>("findings");
  const lineCount = el<HTMLElement>("line-count");
  const legend = el<HTMLElement>("severity-legend");
  el<HTMLElement>("rule-count").textContent = `${catalog.rules.length} rules · SDK ${catalog.sdk_version}`;
  renderLegend(legend, catalog);

  const update = (): void => {
    const outcome = scanCode(catalog, input.value);
    lineCount.textContent = `${outcome.lines} line${outcome.lines === 1 ? "" : "s"}`;
    renderFindings(findings, outcome.findings);
  };

  input.addEventListener("input", update);
  el<HTMLButtonElement>("load-example").addEventListener("click", () => {
    input.value = EXAMPLE;
    update();
    input.focus();
  });
  update();
}

const FRAME_LABELS = [
  "marker",
  "scheme",
  "method",
  "target",
  "body hash",
  "nonce",
  "sender",
  "receiver",
];

function setupAuth(spec: AuthSpec): void {
  const form = el<HTMLFormElement>("auth-form");
  const lines = el<HTMLOListElement>("frame-lines");
  const hash = el<HTMLElement>("body-hash");
  const badges = el<HTMLElement>("auth-badges");
  const scheme = el<HTMLSelectElement>("auth-scheme");
  const schemeHeader = el<HTMLInputElement>("auth-scheme-header");

  const syncScheme = (): void => {
    schemeHeader.value = scheme.value;
  };
  scheme.addEventListener("change", syncScheme);
  syncScheme();

  const render = (payload: string[], bodyHash: string, valid: boolean, golden: boolean, issues: { field: string; problem: string }[]): void => {
    lines.innerHTML = payload
      .map((line, index) => {
        const isHash = index === 4;
        return `<li class="${isHash ? "hash-row" : ""}">
          <span class="frame__key">${FRAME_LABELS[index] ?? `line ${index + 1}`}</span>
          <span class="frame__val">${escapeHtml(line)}</span>
        </li>`;
      })
      .join("");
    hash.textContent = bodyHash;
    badges.innerHTML = [
      `<span class="badge ${valid ? "badge--ok" : "badge--bad"}">${valid ? "shape ok" : "shape invalid"}</span>`,
      `<span class="badge ${golden ? "badge--gold" : ""}">${golden ? "golden vector" : "custom input"}</span>`,
    ].join("");
    if (issues.length > 0) {
      lines.insertAdjacentHTML(
        "afterend",
        `<ul class="frame__issues" id="frame-issues">${issues
          .map((issue) => `<li>${escapeHtml(issue.field)}: ${escapeHtml(issue.problem)}</li>`)
          .join("")}</ul>`,
      );
    } else {
      document.getElementById("frame-issues")?.remove();
    }
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const input: AuthInput = {
      method: el<HTMLInputElement>("auth-method").value,
      target: el<HTMLInputElement>("auth-target").value,
      body: el<HTMLTextAreaElement>("auth-body").value,
      nonce: el<HTMLInputElement>("auth-nonce").value,
      sender: el<HTMLInputElement>("auth-sender").value,
      receiver: el<HTMLInputElement>("auth-receiver").value,
      scheme: scheme.value,
    };
    try {
      const result = await inspectAuth(input, spec);
      render(result.payload, result.bodySha256, result.valid, result.goldenMatch, result.issues);
    } catch (error) {
      badges.innerHTML = `<span class="badge badge--bad">${escapeHtml(String(error))}</span>`;
    }
  });

  // Load the golden vector on first render so the page shows a real payload.
  const sender = spec.golden_vectors.sender_sr25519;
  el<HTMLInputElement>("auth-sender").value = sender;
  el<HTMLInputElement>("auth-receiver").value = spec.golden_vectors.receiver;
  void form.requestSubmit();
}

async function main(): Promise<void> {
  setupTabs();
  try {
    const [catalog, spec] = await Promise.all([loadRules(), loadAuthSpec()]);
    setupScan(catalog);
    setupAuth(spec);
  } catch (error) {
    el<HTMLElement>("findings").innerHTML = `<p class="finding__sev">Catalog load failed: ${escapeHtml(String(error))}</p>`;
  }
}

void main();
