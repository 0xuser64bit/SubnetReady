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

export interface EngineRequest {
  id: number;
  kind: "check" | "migrate" | "explain";
  text: string;
  name: string;
}

export type EngineResponse =
  | { type: "ready" }
  | { type: "failed"; error: string }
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
