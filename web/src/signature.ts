/** Made-up signatures: the exact text a signed request commits to. */
import { inspectAuth, type AuthResult } from "./auth";
import { copyFrom, el, errorText } from "./dom";
import { escapeHtml } from "./format";
import type { AuthInput, AuthSpec } from "./types";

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

export function setUpSignature(spec: AuthSpec): void {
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
    metaEl.textContent = `${bytes} ${bytes === 1 ? "byte" : "bytes"} of UTF-8, hashed exactly as typed`;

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
        .map((issue) => `<li><code>${escapeHtml(issue.field)}</code> ${escapeHtml(issue.problem)}</li>`)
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
    void copyFrom(copyPayload, lastPayload.join("\n"));
  });

  fillGolden("sr25519");
}
