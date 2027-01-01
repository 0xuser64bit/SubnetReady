/** Made-up code: every name and argument, checked against the released SDK. */
import { copyFrom, el, errorText, showToast } from "./dom";
import type { Engine } from "./engine";
import { escapeHtml, formatInline, sevPill } from "./format";
import type { Say } from "./vernon";
import type { CheckResult, Finding, RulesCatalog, Sample } from "./types";

const MAX_RENDERED_FINDINGS = 150;
const MAX_FILE_BYTES = 200 * 1024;
const SLOW_CHECK_MS = 150;

function renderFindingCard(finding: Finding): string {
  const notes = [
    finding.fixable ? "fixable" : "",
    finding.confidence === "likely" ? "type guessed" : "",
  ].filter(Boolean);
  return `<article class="finding finding--${finding.severity}">
    <div class="finding__top">
      ${sevPill(finding.severity)}
      <span class="finding__loc">line ${finding.line}${notes.length > 0 ? `, ${notes.join(", ")}` : ""}</span>
      <code class="finding__id">${escapeHtml(finding.rule_id)}</code>
    </div>
    <h4>${formatInline(finding.message)}</h4>
    <code class="finding__old">${escapeHtml(finding.matched)}</code>
    <p class="finding__fix"><span class="finding__fix-label">Fix</span>${formatInline(finding.replacement)}</p>
    <a class="finding__src" href="${escapeHtml(finding.rule_source)}" target="_blank" rel="noopener">Official docs<span class="sr-only"> for ${escapeHtml(finding.title)} (opens in a new tab)</span></a>
  </article>`;
}

/** Returns what Vernon has to say about the code that is there now. */
export function setUpScan(
  catalog: RulesCatalog,
  samples: Sample[],
  engine: () => Engine,
  say: Say,
): () => string {
  const input = el<HTMLTextAreaElement>("code-input");
  const gutter = el("line-gutter");
  const findingsHost = el("findings");
  const summary = el("scan-summary");
  const lineCount = el("line-count");
  const editorFile = el("editor-file");
  const shell = el("code-shell");
  const fileInput = el<HTMLInputElement>("file-input");
  const copyReport = el<HTMLButtonElement>("copy-report");
  const applyFixes = el<HTMLButtonElement>("apply-fixes");
  const chipsHost = el("sample-chips");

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
    `<div class="empty${ok ? " empty--ok" : ""}"><h4>${escapeHtml(title)}</h4><p>${escapeHtml(body)}</p></div>`;

  // Never leave the previous result next to code it does not describe.
  const showNoResult = (status: string, title: string, body: string): void => {
    current = null;
    copyReport.disabled = true;
    applyFixes.hidden = true;
    summary.textContent = status;
    findingsHost.innerHTML = empty(title, body, false);
  };

  const opinion = (): string => {
    if (current === null || input.value.trim() === "") return "empty";
    if (current.syntax_error !== undefined) return "broken";
    if (beforeFixes !== null) return "fixed";
    if ((current.findings ?? []).length > 0) return "found";
    return (current.references_checked ?? 0) > 0 ? "clean" : "nothing";
  };

  const render = (result: CheckResult): void => {
    current = result;
    say(opinion());
    copyReport.disabled = false;
    const findings = result.findings ?? [];
    const fixable = findings.filter((finding) => finding.fixable).length;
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
      summary.textContent = `${findings.length} ${findings.length === 1 ? "finding" : "findings"}${evidence ? `, ${evidence}` : ""}`;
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
    const python = engine();
    try {
      const result = await python.check(input.value, fileName);
      if (mine === ticket) render(result);
    } catch (error) {
      if (mine !== ticket) return;
      const [status, advice] = python.unavailable
        ? ["The engine did not start", "Change the code to try again, or use the CLI."]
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
    engine()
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
      showToast(`The browser could not read ${file.name}.`);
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
    const report = { file: fileName, findings: current?.findings ?? [] };
    void copyFrom(copyReport, JSON.stringify(report, null, 2));
  });

  const first = samples[0];
  if (first !== undefined) setContent(first.text, first.name, first);
  return opinion;
}
