import type { AuthInput, AuthSpec, GoldenVector } from "./types";

export interface AuthResult {
  payload: string[];
  bodySha256: string;
  issues: { field: string; problem: string }[];
  valid: boolean;
  goldenMatch: boolean;
  goldenPayload: string[];
}

// The nonce is kept as a string end to end: it exceeds Number.MAX_SAFE_INTEGER.
async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join(
    "",
  );
}

export function buildPayload(input: AuthInput, bodyHash: string): string[] {
  return [
    "btauth/1",
    input.scheme,
    input.method.toUpperCase(),
    input.target,
    bodyHash,
    input.nonce,
    input.sender,
    input.receiver || "-",
  ];
}

export async function inspectAuth(input: AuthInput, spec: AuthSpec): Promise<AuthResult> {
  const bodyHash = await sha256Hex(input.body);
  const payload = buildPayload(input, bodyHash);
  const issues: { field: string; problem: string }[] = [];

  if (!input.method || input.method !== input.method.toUpperCase()) {
    issues.push({ field: "method", problem: "Use an uppercase HTTP method" });
  }
  if (!input.target.startsWith("/") || /\s/.test(input.target)) {
    issues.push({ field: "target", problem: "Use a percent-encoded target starting with /" });
  }
  if (!/^[0-9]+$/.test(input.nonce)) {
    issues.push({ field: "nonce", problem: "Nonce must be a decimal string (never parsed)" });
  }
  if (!input.sender.trim()) {
    issues.push({ field: "sender", problem: "Sender SS58 is required" });
  }
  if (!spec.schemes.includes(input.scheme)) {
    issues.push({ field: "scheme", problem: "Unknown crypto scheme" });
  }

  const golden = spec.golden_vectors;
  const goldenInput = input.scheme === "ed25519" ? goldenInputFor(golden, "ed25519") : goldenInputFor(golden, "sr25519");
  const goldenPayload = buildPayload(goldenInput, golden.body_sha256);
  const goldenMatch =
    JSON.stringify(payload) === JSON.stringify(goldenPayload) && bodyHash === golden.body_sha256;

  return {
    payload,
    bodySha256: bodyHash,
    issues,
    valid: issues.length === 0,
    goldenMatch,
    goldenPayload,
  };
}

function goldenInputFor(golden: GoldenVector, scheme: "sr25519" | "ed25519"): AuthInput {
  return {
    method: golden.method,
    target: golden.target,
    body: golden.body,
    nonce: golden.nonce,
    sender: scheme === "ed25519" ? golden.sender_ed25519 : golden.sender_sr25519,
    receiver: golden.receiver,
    scheme,
  };
}
