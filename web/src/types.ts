export type Severity = "critical" | "high" | "medium" | "low";

export interface Rule {
  id: string;
  title: string;
  severity: Severity;
  pattern: string;
  message: string;
  replacement: string;
  source: string;
  tags: string[];
}

export interface RulesCatalog {
  schema_version: number;
  source: string;
  sdk_version: string;
  rules: Rule[];
}

export interface Finding {
  rule: Rule;
  line: number;
  column: number;
  matched: string;
  ruleIndex: number;
}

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
