import "./styles.css";
import { inspectAuth, type AuthResult } from "./auth";
import { loadAuthSpec, loadRules } from "./catalog";
import { HERO_SAMPLE, SAMPLES } from "./samples";
import { countBySeverity, scanCode, type ScanOutcome } from "./scan";
import type { AuthInput, AuthSpec, Finding, RulesCatalog, Severity } from "./types";

const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];
const PAYLOAD_FIELDS = [
  "Marker",
  "Scheme",
  "Method",
  "Target",
  "Body hash",
  "Nonce",
  "Sender",
  "Receiver",
];
const MAX_RENDERED_FINDINGS = 150;
const MAX_FILE_BYTES = 200 * 1024;

type ToolName = "scan" | "auth";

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

/** Escape copy and turn `backticked` spans into inline code. */
function formatInline(text: string): string {
  return escapeHtml(text).replace(/`([^`]+)`/g, "<code>$1</code>");
}

function prefersReducedMotion(): boolean {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

let toastTimer: number | undefined;

function showToast(message: string): void {
  const toast = el("toast");
  toast.textContent = message;
  toast.classList.add("is-visible");
  if (toastTimer !== undefined) window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 2000);
}

async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // fall through to the legacy path
    }
  }
  const helper = document.createElement("textarea");
  helper.value = text;
  helper.setAttribute("readonly", "");
  helper.style.position = "fixed";
  helper.style.top = "0";
  helper.style.left = "-9999px";
  document.body.append(helper);
  helper.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  }
  helper.remove();
  return ok;
}

const copyTimers = new WeakMap<HTMLButtonElement, number>();

async function copyWithFeedback(
  button: HTMLButtonElement,
  text: string,
  okMessage: string,
): Promise<void> {
  const ok = await copyText(text);
  if (!ok) {
    showToast("Couldn't copy — select the text and copy it manually.");
    return;
  }
  showToast(okMessage);
  const label = button.dataset.label ?? button.textContent?.trim() ?? "Copy";
  button.dataset.label = label;
  button.textContent = "Copied";
  button.classList.add("is-done");
  const existing = copyTimers.get(button);
  if (existing !== undefined) window.clearTimeout(existing);
  const timer = window.setTimeout(() => {
    button.textContent = label;
    button.classList.remove("is-done");
    copyTimers.delete(button);
  }, 1600);
  copyTimers.set(button, timer);
}

function sevPill(severity: Severity): string {
  return `<span class="sev sev--${severity}">${severity}</span>`;
}

function countFindings(findings: Finding[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const finding of findings) counts[finding.rule.severity] += 1;
  return counts;
}

/* ------------------------------------------------------------------ tabs */

function setupTabs(): (name: ToolName) => void {
  const tabs = Array.from(document.querySelectorAll<HTMLButtonElement>("[role='tab'][data-tab]"));
  const panels: Record<ToolName, HTMLElement> = {
    scan: el("scan-panel"),
    auth: el("auth-panel"),
  };

  const activate = (name: ToolName, focusTab = false): void => {
    for (const tab of tabs) {
      const active = tab.dataset.tab === name;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      if (active && focusTab) tab.focus();
    }
    panels.scan.hidden = name !== "scan";
    panels.auth.hidden = name !== "auth";
  };

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(tab.dataset.tab === "auth" ? "auth" : "scan"));
    tab.addEventListener("keydown", (event) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      let nextIndex = index;
      if (event.key === "ArrowLeft") nextIndex = (index - 1 + tabs.length) % tabs.length;
      if (event.key === "ArrowRight") nextIndex = (index + 1) % tabs.length;
      if (event.key === "Home") nextIndex = 0;
      if (event.key === "End") nextIndex = tabs.length - 1;
      const next = tabs[nextIndex];
      if (next === undefined) return;
      activate(next.dataset.tab === "auth" ? "auth" : "scan", true);
    });
  });

  return (name: ToolName) => activate(name);
}

/* ------------------------------------------------------------- hero report */

function renderHero(catalog: RulesCatalog): void {
  const outcome = scanCode(catalog, HERO_SAMPLE.text);
  el("hero-count").textContent = `${outcome.findings.length} findings`;
  el("hero-file").textContent = HERO_SAMPLE.name;
  el("hero-meta").textContent = `SDK v10 snippet · ${outcome.lines} lines`;
  el("hero-meta").setAttribute("title", "Generated by the same rule engine as the scanner");

  const list = el("hero-findings");
  if (outcome.findings.length === 0) {
    list.innerHTML = `<li class="report__item"><h3>No findings in this example.</h3><p class="report__fix">Open the scanner to test your own code.</p></li>`;
  } else {
    list.innerHTML = outcome.findings
      .slice(0, 3)
      .map(
        (finding) => `<li class="report__item">
          <div class="report__meta">
            ${sevPill(finding.rule.severity)}
            <span class="report__loc">line ${finding.line}:${finding.column}</span>
          </div>
          <h3>${escapeHtml(finding.rule.title)}</h3>
          <code class="report__old">${escapeHtml(finding.matched)}</code>
          <p class="report__fix">${formatInline(finding.rule.replacement)}</p>
        </li>`,
      )
      .join("");
  }

  el("hero-more").innerHTML = `See all ${outcome.findings.length} findings in the scanner <span aria-hidden="true">↓</span>`;
  el("stat-rules").textContent = String(catalog.rules.length);
  el("stat-sdk").textContent = catalog.sdk_version;
}

/* ---------------------------------------------------------------- scanner */

function renderFindingCard(finding: Finding): string {
  const rule = finding.rule;
  return `<article class="finding finding--${rule.severity}">
    <div class="finding__top">
      ${sevPill(rule.severity)}
      <span class="finding__loc">line ${finding.line}:${finding.column}</span>
      <code class="finding__id">${escapeHtml(rule.id)}</code>
    </div>
    <h4>${escapeHtml(rule.title)}</h4>
    <code class="finding__old">${escapeHtml(finding.matched)}</code>
    <p class="finding__fix"><span class="finding__fix-label">Fix</span>${formatInline(rule.replacement)}</p>
    <a class="finding__src" href="${escapeHtml(rule.source)}" target="_blank" rel="noopener">Official docs <span aria-hidden="true">↗</span><span class="sr-only"> for ${escapeHtml(rule.title)} (opens in a new tab)</span></a>
  </article>`;
}

function scanToJson(fileName: string, outcome: ScanOutcome): string {
  return JSON.stringify(
    {
      findings: outcome.findings.map((finding) => ({
        rule_id: finding.rule.id,
        title: finding.rule.title,
        severity: finding.rule.severity,
        source: fileName,
        line: finding.line,
        column: finding.column,
        matched: finding.matched,
        message: finding.rule.message,
        replacement: finding.rule.replacement,
        rule_source: finding.rule.source,
        tags: finding.rule.tags,
      })),
      files_scanned: 1,
      files_skipped: 0,
      counts: countFindings(outcome.findings),
    },
    null,
    2,
  );
}

function setupScan(catalog: RulesCatalog): void {
  const input = el<HTMLTextAreaElement>("code-input");
  const gutter = el("line-gutter");
  const findingsHost = el("findings");
  const summary = el("scan-summary");
  const tally = el("scan-tally");
  const lineCount = el("line-count");
  const editorFile = el("editor-file");
  const shell = el("code-shell");
  const fileInput = el<HTMLInputElement>("file-input");
  const copyReport = el<HTMLButtonElement>("copy-report");
  const sampleChips = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-sample]"));

  el("rule-count").textContent = `${catalog.rules.length} rules`;
  el("catalog-sdk").textContent = catalog.sdk_version;
  el("header-sdk").textContent = catalog.sdk_version;

  let currentOutcome: ScanOutcome = { findings: [], lines: 0 };
  let currentFileName = HERO_SAMPLE.name;
  let fromSample = true;

  const updateGutter = (lines: number): void => {
    let text = "";
    for (let index = 1; index <= Math.max(lines, 1); index += 1) {
      text += index === 1 ? "1" : `\n${index}`;
    }
    gutter.textContent = text;
    gutter.scrollTop = input.scrollTop;
  };

  const render = (): void => {
    const text = input.value;
    const outcome = scanCode(catalog, text);
    currentOutcome = outcome;
    lineCount.textContent = `${outcome.lines} ${outcome.lines === 1 ? "line" : "lines"}`;
    updateGutter(outcome.lines);

    const total = outcome.findings.length;
    const counts = countFindings(outcome.findings);
    tally.innerHTML =
      total === 0
        ? ""
        : SEVERITIES.filter((severity) => counts[severity] > 0)
            .map((severity) => `<span class="sev sev--${severity}">${counts[severity]} ${severity}</span>`)
            .join("");

    if (total === 0) {
      const hasText = text.trim().length > 0;
      summary.textContent = hasText ? "No v10 patterns found" : "Waiting for source text";
      findingsHost.innerHTML = hasText
        ? `<div class="empty">
            <span class="empty__check" aria-hidden="true">✓</span>
            <div>
              <h4>No v10 patterns found</h4>
              <p>Nothing here matches the ${catalog.rules.length} rules in the current catalog. If it runs on v11, it’s ready to ship.</p>
            </div>
          </div>`
        : `<div class="empty empty--idle">
            <div>
              <h4>Nothing to scan yet</h4>
              <p>Paste code or open a file, or pick one of the examples above. Edits scan as you type.</p>
            </div>
          </div>`;
      return;
    }

    summary.textContent = `${total} ${total === 1 ? "finding" : "findings"} in ${currentFileName}`;
    const overflow =
      total > MAX_RENDERED_FINDINGS
        ? `<p class="results__note">Showing the first ${MAX_RENDERED_FINDINGS} of ${total} findings. Use the CLI for the complete report.</p>`
        : "";
    findingsHost.innerHTML =
      outcome.findings.slice(0, MAX_RENDERED_FINDINGS).map(renderFindingCard).join("") + overflow;
  };

  const setContent = (text: string, fileName: string, sampleId: string | null): void => {
    currentFileName = fileName;
    fromSample = sampleId !== null;
    editorFile.textContent = fileName;
    input.value = text;
    input.scrollTop = 0;
    for (const chip of sampleChips) chip.classList.toggle("is-active", chip.dataset.sample === sampleId);
    render();
  };

  for (const chip of sampleChips) {
    chip.addEventListener("click", () => {
      const sample = SAMPLES.find((item) => item.id === chip.dataset.sample);
      if (sample !== undefined) setContent(sample.text, sample.name, sample.id);
    });
  }

  input.addEventListener("input", () => {
    for (const chip of sampleChips) chip.classList.remove("is-active");
    if (fromSample) {
      fromSample = false;
      currentFileName = "pasted-snippet.txt";
      editorFile.textContent = currentFileName;
    }
    render();
  });

  input.addEventListener(
    "scroll",
    () => {
      gutter.scrollTop = input.scrollTop;
    },
    { passive: true },
  );

  const readFile = async (file: File): Promise<void> => {
    if (file.size > MAX_FILE_BYTES) {
      const kb = Math.round(file.size / 1024);
      showToast(`“${file.name}” is ${kb} KB — 200 KB max. Try a smaller file or paste an excerpt.`);
      return;
    }
    try {
      const text = await file.text();
      setContent(text, file.name, null);
      showToast(`Scanned ${file.name} locally`);
    } catch {
      showToast(`Couldn’t read ${file.name}`);
    }
  };

  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (file !== undefined) void readFile(file);
    fileInput.value = "";
  });

  let dragDepth = 0;
  shell.addEventListener("dragenter", (event) => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    dragDepth += 1;
    shell.classList.add("is-dragging");
  });
  shell.addEventListener("dragover", (event) => {
    if (!event.dataTransfer?.types.includes("Files")) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
  });
  shell.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) shell.classList.remove("is-dragging");
  });
  shell.addEventListener("drop", (event) => {
    const file = event.dataTransfer?.files?.[0];
    event.preventDefault();
    dragDepth = 0;
    shell.classList.remove("is-dragging");
    if (file !== undefined) void readFile(file);
  });

  copyReport.addEventListener("click", () => {
    void copyWithFeedback(copyReport, scanToJson(currentFileName, currentOutcome), "JSON report copied");
  });

  setContent(HERO_SAMPLE.text, HERO_SAMPLE.name, HERO_SAMPLE.id);
}

/* --------------------------------------------------------------- rulebook */

function setupRulebook(catalog: RulesCatalog): void {
  const filtersHost = el("rule-filters");
  const list = el("rule-list");
  const counts = countBySeverity(catalog.rules);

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
    .map((rule, index) => {
      const number = String(index + 1).padStart(2, "0");
      const tags = rule.tags.map((tag) => escapeHtml(tag)).join(" · ");
      return `<article class="rule" data-severity="${rule.severity}">
        <div class="rule__index" aria-hidden="true">${number}</div>
        <div class="rule__body">
          <div class="rule__head">
            <h3>${escapeHtml(rule.title)}</h3>
            ${sevPill(rule.severity)}
          </div>
          <p class="rule__msg">${formatInline(rule.message)}</p>
          <p class="rule__fix"><span class="rule__fix-label">v11 fix</span><span>${formatInline(rule.replacement)}</span></p>
        </div>
        <div class="rule__side">
          <code class="rule__id">${escapeHtml(rule.id)}</code>
          <span class="rule__tags">${tags}</span>
          <a class="rule__src" href="${escapeHtml(rule.source)}" target="_blank" rel="noopener">Docs <span aria-hidden="true">↗</span><span class="sr-only"> for ${escapeHtml(rule.title)} (opens in a new tab)</span></a>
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

/* ------------------------------------------------------------------ btauth */

function setupAuth(spec: AuthSpec): void {
  const form = el<HTMLFormElement>("auth-form");
  const schemeSelect = el<HTMLSelectElement>("auth-scheme");
  const methodInput = el<HTMLInputElement>("auth-method");
  const targetInput = el<HTMLInputElement>("auth-target");
  const bodyInput = el<HTMLTextAreaElement>("auth-body");
  const nonceInput = el<HTMLInputElement>("auth-nonce");
  const senderInput = el<HTMLInputElement>("auth-sender");
  const receiverInput = el<HTMLInputElement>("auth-receiver");
  const linesHost = el<HTMLOListElement>("frame-lines");
  const hashEl = el("body-hash");
  const metaEl = el("body-meta");
  const badges = el("auth-badges");
  const issuesEl = el<HTMLUListElement>("auth-issues");
  const copyPayload = el<HTMLButtonElement>("copy-payload");
  const vectorChips = Array.from(document.querySelectorAll<HTMLButtonElement>("[data-vector]"));

  schemeSelect.innerHTML = spec.schemes
    .map((scheme) => `<option value="${escapeHtml(scheme)}">${escapeHtml(scheme)}</option>`)
    .join("");

  let lastPayload: string[] = [];
  let latestRequest = 0;
  let debounceTimer: number | undefined;

  const setChip = (vector: string | null): void => {
    for (const chip of vectorChips) chip.classList.toggle("is-active", chip.dataset.vector === vector);
  };

  const readInput = (): AuthInput => ({
    method: methodInput.value.trim(),
    target: targetInput.value,
    body: bodyInput.value,
    nonce: nonceInput.value.trim(),
    sender: senderInput.value.trim(),
    receiver: receiverInput.value.trim(),
    scheme: schemeSelect.value,
  });

  const render = (result: AuthResult, body: string): void => {
    lastPayload = result.payload;
    linesHost.innerHTML = result.payload
      .map(
        (value, index) => `<li${index === 4 ? ' class="is-hash"' : ""}>
          <span class="payload__n" aria-hidden="true">${index + 1}</span>
          <span class="payload__k">${PAYLOAD_FIELDS[index] ?? `Line ${index + 1}`}</span>
          <span class="payload__v">${escapeHtml(value)}</span>
        </li>`,
      )
      .join("");
    hashEl.textContent = result.bodySha256;
    const bytes = new TextEncoder().encode(body).length;
    metaEl.textContent = `UTF-8 · ${bytes} ${bytes === 1 ? "byte" : "bytes"} · hashed exactly as typed`;

    const shapeBadge = result.valid
      ? '<span class="badge badge--ok">Shape valid</span>'
      : '<span class="badge badge--bad">Shape invalid</span>';
    const vectorBadge = result.goldenMatch
      ? '<span class="badge badge--gold">Golden vector match</span>'
      : '<span class="badge badge--neutral">Custom input</span>';
    badges.innerHTML = shapeBadge + vectorBadge;

    if (result.issues.length > 0) {
      issuesEl.hidden = false;
      issuesEl.innerHTML = result.issues
        .map((issue) => `<li><code>${escapeHtml(issue.field)}</code> — ${escapeHtml(issue.problem)}</li>`)
        .join("");
    } else {
      issuesEl.hidden = true;
      issuesEl.innerHTML = "";
    }
  };

  const run = async (input: AuthInput): Promise<void> => {
    const ticket = ++latestRequest;
    try {
      const result = await inspectAuth(input, spec);
      if (ticket !== latestRequest) return;
      render(result, input.body);
    } catch (error) {
      if (ticket !== latestRequest) return;
      const message = error instanceof Error ? error.message : String(error);
      badges.innerHTML = `<span class="badge badge--bad">${escapeHtml(message)}</span>`;
    }
  };

  const scheduleRun = (): void => {
    if (debounceTimer !== undefined) window.clearTimeout(debounceTimer);
    debounceTimer = window.setTimeout(() => {
      void run(readInput());
    }, 110);
  };

  const fillGolden = (scheme: string): void => {
    const golden = spec.golden_vectors;
    methodInput.value = golden.method;
    targetInput.value = golden.target;
    bodyInput.value = golden.body;
    nonceInput.value = golden.nonce;
    schemeSelect.value = scheme;
    senderInput.value = scheme === "ed25519" ? golden.sender_ed25519 : golden.sender_sr25519;
    receiverInput.value = golden.receiver;
    setChip(scheme);
    if (debounceTimer !== undefined) window.clearTimeout(debounceTimer);
    void run(readInput());
  };

  form.addEventListener("input", () => {
    setChip(null);
    scheduleRun();
  });
  schemeSelect.addEventListener("change", () => {
    setChip(null);
    scheduleRun();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (debounceTimer !== undefined) window.clearTimeout(debounceTimer);
    void run(readInput());
  });
  for (const chip of vectorChips) {
    chip.addEventListener("click", () => {
      fillGolden(chip.dataset.vector === "ed25519" ? "ed25519" : "sr25519");
    });
  }
  copyPayload.addEventListener("click", () => {
    if (lastPayload.length === 0) return;
    void copyWithFeedback(copyPayload, lastPayload.join("\n"), "Payload copied — 8 lines, no trailing newline");
  });

  fillGolden("sr25519");
}

/* ------------------------------------------------------------------- boot */

function setupCopyButtons(): void {
  for (const button of document.querySelectorAll<HTMLButtonElement>("[data-copy]")) {
    button.dataset.label = button.textContent?.trim() ?? "Copy";
    button.addEventListener("click", () => {
      void copyWithFeedback(button, button.dataset.copy ?? "", "Copied to clipboard");
    });
  }
}

async function main(): Promise<void> {
  const activateTool = setupTabs();
  setupCopyButtons();

  for (const link of document.querySelectorAll<HTMLAnchorElement>("[data-tool-link]")) {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      activateTool(link.dataset.toolLink === "auth" ? "auth" : "scan");
      el("playground").scrollIntoView({
        behavior: prefersReducedMotion() ? "auto" : "smooth",
        block: "start",
      });
    });
  }

  try {
    const [catalog, spec] = await Promise.all([loadRules(), loadAuthSpec()]);
    renderHero(catalog);
    setupScan(catalog);
    setupRulebook(catalog);
    setupAuth(spec);
  } catch (error) {
    const message = escapeHtml(error instanceof Error ? error.message : String(error));
    el("hero-count").textContent = "catalog unavailable";
    el("hero-findings").innerHTML = `<li class="report__item"><h3>Could not load the rule catalog.</h3><p class="report__fix">Reload the page, or use the CLI from the repository.</p></li>`;
    el("scan-summary").textContent = "Catalog unavailable";
    el("findings").innerHTML = `<div class="empty empty--idle"><div><h4>Catalog failed to load</h4><p>${message}</p></div></div>`;
    el("rule-list").innerHTML = `<p class="results__note">Rule catalog failed to load: ${message}</p>`;
  }
}

void main();
