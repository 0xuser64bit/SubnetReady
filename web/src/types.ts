export type Severity = "critical" | "high" | "medium" | "low";

export interface Rule {
  id: string;
  title: string;
  severity: Severity;
  category: string;
  message: string;
  replacement: string;
  source: string;
  tags: string[];
  example: string;
}

export interface RulesCatalog {
  sdk_version: string;
  surface: Record<string, number>;
  rules: Rule[];
}

export interface Finding {
  rule_id: string;
  title: string;
  severity: Severity;
  source: string;
  line: number;
  column: number;
  matched: string;
  message: string;
  replacement: string;
  rule_source: string;
  confidence: "resolved" | "likely";
  fixable: boolean;
}

export interface CheckResult {
  ok: boolean;
  syntax_error?: string;
  references_checked?: number;
  findings?: Finding[];
}

export interface MigrateResult {
  changed: boolean;
  syntax_error?: string;
  code?: string;
  rewrites?: number;
  needs_decision?: Finding[];
}

export interface Explanation {
  query: string;
  status: "current" | "removed" | "unknown";
  [key: string]: unknown;
}

export interface Sample extends CheckResult {
  id: string;
  name: string;
  label: string;
  text: string;
}

export type Ending = "paid" | "poisoned" | "broke" | "jammed" | "tipped" | "refused";

export interface Person {
  id: string;
  name: string;
  trade: string;
  wants: string;
  wrong: string;
  says: Record<string, string>;
}

/** One fake answer that worked. */
export interface Crime {
  ending: Ending;
  how: string;
  says: string;
  weakness: string;
  advice: string;
  question: string;
  answer: string;
  share: number;
  line: number;
  line_text: string;
  error: string;
  same_as: string;
  test: string;
}

export interface Turn {
  forger: string;
  name: string;
  ending: Ending;
  share: number;
  tries: number;
  allowed: boolean;
  says: string;
  face_value: number;
  on_the_money: string;
  crimes: Crime[];
}

export interface Account {
  till: string;
  sound: boolean;
  face_value: number;
  on_the_money: string;
  honest: { pay: number; paid_on: number; questions: number };
  turns: Turn[];
  tests: string;
}

/** The parts of the banknote that a visit changes. */
export interface Plate {
  value: string;
  under: string;
  promise: [string, string];
  sitter: string;
  name: string;
  office: string;
  signature: string;
  latent: string;
  label: string;
  holes: { forger: string; d: string; at: string }[];
  lamp?: string;
}

export interface Till {
  id: string;
  name: string;
  label: string;
  about: string;
  text: string;
  account: Account;
  plates: Plate[];
}

export type VisitEvent =
  | { type: "blank"; note: string }
  | { type: "open"; till: string }
  | { type: "asked"; number: number }
  | { type: "honest"; worth: number; hits: number; questions: number; solving: number }
  | { type: "window"; forger: string }
  | { type: "note"; forger: string; how: string }
  | { type: "turn"; forger: string; turn: Turn; plate: Plate };

export type VisitResult = { account: Account; question: string } | { failed: string };

export interface Progress {
  tries: number;
  share: number;
  answer: string;
  sold: boolean;
  account?: Account;
  plate?: Plate;
}

export type SlipResult =
  | {
      ending: Ending;
      right: boolean;
      share: number;
      line: number;
      line_text: string;
      error: string;
      says: string;
    }
  | { failed: string };

/** Oda's repair: the whole new text, and whom each check in it stops. */
export type MendResult =
  | { text: string; checks: string[]; unseeded: boolean }
  | { failed: string };

export interface EngineRequest {
  id: number;
  kind: "check" | "migrate" | "explain" | "visit" | "engrave" | "slip" | "note" | "mend";
  text: string;
  name: string;
  extra: string;
}

export type EngineResponse =
  | { type: "ready" }
  | { type: "failed"; error: string }
  | { type: "event"; event: VisitEvent }
  | { type: "result"; id: number; value: unknown }
  | { type: "error"; id: number; error: string };

export interface GoldenVector {
  sender_sr25519: string;
  sender_ed25519: string;
  receiver: string;
  nonce: string;
  method: string;
  target: string;
  body: string;
  body_sha256: string;
  ed25519_signature: string;
}

export interface AuthSpec {
  schema_version: number;
  version_marker: string;
  header_version: string;
  headers: Record<string, string>;
  schemes: string[];
  source: string;
  note: string;
  golden_vectors: GoldenVector;
}

export interface AuthInput {
  method: string;
  target: string;
  body: string;
  nonce: string;
  sender: string;
  receiver: string;
  scheme: string;
}

/** What a local chain paid the crew, recorded by scripts/witness.py. */
export interface Incentive {
  netuid: number;
  sdk: string;
  rounds: number;
  incentive: { "summary.py": Record<string, number>; "sound.py": Record<string, number> };
}

/** One request of `btauth probe`, with the recorded answer of a miner that checks signatures. */
export interface Letter {
  id: string;
  title: string;
  accepted: boolean;
  advice: string;
  status: number;
}
