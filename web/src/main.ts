import "./styles.css";
import { inspectAuth, type AuthResult } from "./auth";
import { loadAuthSpec, loadRules, loadSamples } from "./catalog";
import { Engine } from "./engine";
import type {
  AuthInput,
  AuthSpec,
  CheckResult,
  Explanation,
  Finding,
  RulesCatalog,
  Sample,
  Severity,
} from "./types";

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
const SLOW_CHECK_MS = 150;

const TOOLS = ["scan", "lookup", "auth"] as const;
type ToolName = (typeof TOOLS)[number];

function toolName(value: string | undefined): ToolName {
  return TOOLS.find((name) => name === value) ?? "scan";
}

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

function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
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

function countSeverities(items: { severity: Severity }[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const item of items) counts[item.severity] += 1;
  return counts;
}

/* ------------------------------------------------------------------ tabs */

function setupTabs(): (name: ToolName) => void {
  const tabs = Array.from(document.querySelectorAll<HTMLButtonElement>("[role='tab'][data-tab]"));
  const panels: Record<ToolName, HTMLElement> = {
    scan: el("scan-panel"),
    lookup: el("lookup-panel"),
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
    for (const tool of TOOLS) panels[tool].hidden = tool !== name;
  };

  tabs.forEach((tab, index) => {
    tab.addEventListener("click", () => activate(toolName(tab.dataset.tab)));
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
      activate(toolName(next.dataset.tab), true);
    });
  });

  return (name: ToolName) => activate(name);
}

/* ------------------------------------------------------------- hero report */

function renderHero(catalog: RulesCatalog, sample: Sample): void {
  const findings = sample.findings ?? [];
  el("hero-count").textContent = `${findings.length} findings`;
  el("hero-file").textContent = sample.name;
  el("hero-meta").textContent = `checked against bittensor ${catalog.sdk_version}`;
  el("hero-findings").innerHTML = findings
    .slice(0, 3)
    .map((finding) => {
      const line = sample.text.split("\n")[finding.line - 1]?.trim() ?? finding.matched;
      return `<li class="report__item">
          <div class="report__meta">
            ${sevPill(finding.severity)}
            <span class="report__loc">line ${finding.line}</span>
          </div>
          <h2>${escapeHtml(finding.title)}</h2>
          <code class="report__old">${escapeHtml(line)}</code>
          <p class="report__fix">${formatInline(finding.replacement)}</p>
        </li>`;
    })
    .join("");
  el("hero-more").innerHTML = `See all ${findings.length} findings <span aria-hidden="true">↓</span>`;
  const symbols = Object.values(catalog.surface).reduce((sum, count) => sum + count, 0);
  el("stat-surface").textContent = symbols.toLocaleString("en-US");
  el("stat-rules").textContent = String(catalog.rules.length);
}

/* ---------------------------------------------------------------- scanner */

function renderFindingCard(finding: Finding): string {
  const notes = [
    finding.fixable ? "fixable" : "",
    finding.confidence === "likely" ? "likely" : "",
  ].filter(Boolean);
  return `<article class="finding finding--${finding.severity}">
    <div class="finding__top">
      ${sevPill(finding.severity)}
      <span class="finding__loc">line ${finding.line}:${finding.column}${notes.length > 0 ? ` · ${notes.join(" · ")}` : ""}</span>
      <code class="finding__id">${escapeHtml(finding.rule_id)}</code>
    </div>
    <h4>${formatInline(finding.message)}</h4>
    <code class="finding__old">${escapeHtml(finding.matched)}</code>
    <p class="finding__fix"><span class="finding__fix-label">Fix</span>${formatInline(finding.replacement)}</p>
    <a class="finding__src" href="${escapeHtml(finding.rule_source)}" target="_blank" rel="noopener">Official docs <span aria-hidden="true">↗</span><span class="sr-only"> for ${escapeHtml(finding.title)} (opens in a new tab)</span></a>
  </article>`;
}

function setupScan(catalog: RulesCatalog, samples: Sample[], engine: Engine): void {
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
  const applyFixes = el<HTMLButtonElement>("apply-fixes");
  const chipsHost = el("sample-chips");

  el("catalog-sdk").textContent = catalog.sdk_version;
  chipsHost.innerHTML = samples
    .map(
      (sample) =>
        `<button class="chip" type="button" data-sample="${sample.id}">${escapeHtml(sample.label)}</button>`,
    )
    .join("");
  const chips = Array.from(chipsHost.querySelectorAll<HTMLButtonElement>("[data-sample]"));

  let current: CheckResult | null = null;
  let fileName = "";
  let beforeFixes: string | null = null;
  let ticket = 0;
  let debounce: number | undefined;

  const updateGutter = (): void => {
    const lines = input.value.length === 0 ? 0 : input.value.split("\n").length;
    lineCount.textContent = `${lines} ${lines === 1 ? "line" : "lines"}`;
    gutter.textContent = Array.from({ length: Math.max(lines, 1) }, (_, i) => i + 1).join("\n");
    gutter.scrollTop = input.scrollTop;
  };

  const empty = (title: string, body: string, ok: boolean): string =>
    `<div class="empty${ok ? "" : " empty--idle"}">${ok ? '<span class="empty__check" aria-hidden="true">✓</span>' : ""}<div><h4>${escapeHtml(title)}</h4><p>${escapeHtml(body)}</p></div></div>`;

  // Never leave the previous result next to code it does not describe.
  const showNoResult = (status: string, title: string, body: string): void => {
    current = null;
    copyReport.disabled = true;
    applyFixes.hidden = true;
    tally.innerHTML = "";
    summary.textContent = status;
    findingsHost.innerHTML = empty(title, body, false);
  };

  const render = (result: CheckResult): void => {
    current = result;
    copyReport.disabled = false;
    const findings = result.findings ?? [];
    const counts = countSeverities(findings);
    const fixable = findings.filter((finding) => finding.fixable).length;
    tally.innerHTML = SEVERITIES.filter((severity) => counts[severity] > 0)
      .map((severity) => `<span class="sev sev--${severity}">${counts[severity]} ${severity}</span>`)
      .join("");
    applyFixes.hidden = fixable === 0 && beforeFixes === null;
    applyFixes.textContent = fixable > 0 ? `Apply ${fixable} ${fixable === 1 ? "fix" : "fixes"}` : "Undo fixes";

    const checked = result.references_checked ?? 0;
    const evidence =
      checked > 0 ? `${checked} SDK ${checked === 1 ? "reference" : "references"} checked` : "";
    if (result.syntax_error !== undefined) {
      summary.textContent = "This Python does not parse";
      findingsHost.innerHTML = empty("Not analyzed", result.syntax_error, false);
    } else if (input.value.trim().length === 0) {
      summary.textContent = "Waiting for code";
      findingsHost.innerHTML = empty("Nothing to check yet", "Paste code, open a file, or pick an example.", false);
    } else if (findings.length === 0) {
      summary.textContent = evidence || "No problems found";
      findingsHost.innerHTML =
        fileName.endsWith(".py") && checked === 0
          ? empty("No Bittensor code found", "Nothing here uses the SDK, so there was nothing to check.", false)
          : empty(
              "No problems found",
              `Everything recognized here exists in bittensor ${catalog.sdk_version}. Run it on a local chain before you ship.`,
              true,
            );
    } else {
      summary.textContent = `${findings.length} ${findings.length === 1 ? "finding" : "findings"}${evidence ? ` · ${evidence}` : ""}`;
      findingsHost.innerHTML =
        findings.slice(0, MAX_RENDERED_FINDINGS).map(renderFindingCard).join("") +
        (findings.length > MAX_RENDERED_FINDINGS
          ? `<p class="results__note">Showing the first ${MAX_RENDERED_FINDINGS} of ${findings.length}. Use the CLI for the complete report.</p>`
          : "");
    }
  };

  const check = async (): Promise<void> => {
    const mine = (ticket += 1);
    const slow = window.setTimeout(() => {
      if (mine === ticket) showNoResult("Checking…", "Checking your code", "Results appear here in a moment.");
    }, SLOW_CHECK_MS);
    try {
      const result = await engine.check(input.value, fileName);
      if (mine === ticket) render(result);
    } catch (error) {
      if (mine !== ticket) return;
      const [status, advice] = engine.unavailable
        ? ["The engine did not start", "Reload the page, or use the CLI."]
        : ["This code could not be checked", "Try the CLI."];
      showNoResult(status, "Not checked", `${errorText(error)} ${advice}`);
    } finally {
      window.clearTimeout(slow);
    }
  };

  const setContent = (text: string, name: string, sample: Sample | null): void => {
    ticket += 1;
    fileName = name;
    beforeFixes = null;
    editorFile.textContent = name;
    input.value = text;
    input.scrollTop = 0;
    for (const chip of chips) chip.classList.toggle("is-active", chip.dataset.sample === sample?.id);
    updateGutter();
    if (sample !== null) render(sample);
    else void check();
  };

  for (const chip of chips) {
    chip.addEventListener("click", () => {
      const sample = samples.find((item) => item.id === chip.dataset.sample);
      if (sample !== undefined) setContent(sample.text, sample.name, sample);
    });
  }

  input.addEventListener("input", () => {
    beforeFixes = null;
    for (const chip of chips) chip.classList.remove("is-active");
    updateGutter();
    window.clearTimeout(debounce);
    debounce = window.setTimeout(() => void check(), 180);
  });

  // A pasted snippet replaces the example, so guess what kind of file it is.
  input.addEventListener("paste", (event) => {
    const everything = input.selectionStart === 0 && input.selectionEnd === input.value.length;
    if (!everything && input.value.length > 0) return;
    const text = event.clipboardData?.getData("text/plain") ?? "";
    fileName = /^\s*(?:import|from|def|class|async|@|""")/m.test(text)
      ? "pasted.py"
      : /^\s*(?:\$ |#!|btcli|export |pip |uv )/m.test(text)
        ? "pasted.sh"
        : "requirements.txt";
    editorFile.textContent = fileName;
  });

  input.addEventListener("scroll", () => (gutter.scrollTop = input.scrollTop), { passive: true });

  applyFixes.addEventListener("click", () => {
    if (beforeFixes !== null && !(current?.findings ?? []).some((finding) => finding.fixable)) {
      input.value = beforeFixes;
      beforeFixes = null;
      updateGutter();
      void check();
      return;
    }
    const original = input.value;
    applyFixes.disabled = true;
    engine
      .migrate(original, fileName)
      .then((result) => {
        if (input.value !== original || result.code === undefined) return;
        beforeFixes = original;
        input.value = result.code;
        updateGutter();
        const left = result.needs_decision ?? [];
        const verb = result.rewrites === 1 ? "rewrite" : "rewrites";
        showToast(`${result.rewrites} ${verb} applied, ${left.length} left for you`);
        return check();
      })
      .catch((error: unknown) => showToast(errorText(error)))
      .finally(() => (applyFixes.disabled = false));
  });

  const readFile = async (file: File): Promise<void> => {
    if (file.size > MAX_FILE_BYTES) {
      showToast(`“${file.name}” is ${Math.round(file.size / 1024)} KB. The limit here is 200 KB; the CLI has more room.`);
      return;
    }
    try {
      setContent(await file.text(), file.name, null);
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
  const hasFiles = (event: DragEvent): boolean => event.dataTransfer?.types.includes("Files") ?? false;
  shell.addEventListener("dragenter", (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    dragDepth += 1;
    shell.classList.add("is-dragging");
  });
  shell.addEventListener("dragover", (event) => {
    if (hasFiles(event)) event.preventDefault();
  });
  shell.addEventListener("dragleave", () => {
    dragDepth = Math.max(0, dragDepth - 1);
    if (dragDepth === 0) shell.classList.remove("is-dragging");
  });
  shell.addEventListener("drop", (event) => {
    event.preventDefault();
    dragDepth = 0;
    shell.classList.remove("is-dragging");
    const file = event.dataTransfer?.files?.[0];
    if (file !== undefined) void readFile(file);
  });

  copyReport.addEventListener("click", () => {
    void copyWithFeedback(
      copyReport,
      JSON.stringify({ file: fileName, findings: current?.findings ?? [] }, null, 2),
      "JSON report copied",
    );
  });

  const first = samples[0];
  if (first !== undefined) setContent(first.text, first.name, first);
}

/* ----------------------------------------------------------------- lookup */

function setupLookup(engine: Engine): void {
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
      const answer = await engine.explain(query);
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
  void run();
}

/* --------------------------------------------------------------- rulebook */

function setupRulebook(catalog: RulesCatalog): void {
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
          <details class="rule__example"><summary>Example it catches</summary><pre><code>${escapeHtml(rule.example)}</code></pre></details>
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
      const message = errorText(error);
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
      activateTool(toolName(link.dataset.toolLink));
      el("playground").scrollIntoView({
        behavior: prefersReducedMotion() ? "auto" : "smooth",
        block: "start",
      });
    });
  }

  try {
    const [catalog, samples, spec] = await Promise.all([loadRules(), loadSamples(), loadAuthSpec()]);
    const engine = new Engine();
    const status = el("engine-status");
    engine.ready.then(
      () => (status.textContent = "Python engine ready"),
      () => (status.textContent = "Engine unavailable"),
    );
    for (const node of document.querySelectorAll("[data-sdk]")) node.textContent = catalog.sdk_version;
    if (samples[0] !== undefined) renderHero(catalog, samples[0]);
    setupScan(catalog, samples, engine);
    setupLookup(engine);
    setupRulebook(catalog);
    setupAuth(spec);
  } catch (error) {
    const message = escapeHtml(errorText(error));
    el("hero-count").textContent = "catalog unavailable";
    el("hero-findings").innerHTML = `<li class="report__item"><h2>Could not load the rule catalog.</h2><p class="report__fix">Reload the page, or use the CLI from the repository.</p></li>`;
    el("scan-summary").textContent = "Catalog unavailable";
    el("findings").innerHTML = `<div class="empty empty--idle"><div><h4>Catalog failed to load</h4><p>${message}</p></div></div>`;
    el("rule-list").innerHTML = `<p class="results__note">Rule catalog failed to load: ${message}</p>`;
  }
}

void main();
