// The inspector builds the payload in TypeScript, so hold it to the published vectors.
import assert from "node:assert/strict";
import { test } from "node:test";
import spec from "../public/catalog/auth-spec.json" with { type: "json" };
import { inspectAuth } from "../src/auth.ts";
import type { AuthInput } from "../src/types.ts";

const golden = spec.golden_vectors;
const request = (changes: Partial<AuthInput> = {}): AuthInput => ({
  method: golden.method,
  target: golden.target,
  body: golden.body,
  nonce: golden.nonce,
  sender: golden.sender_sr25519,
  receiver: golden.receiver,
  scheme: "sr25519",
  ...changes,
});

test("published vectors match, with the nonce kept as text", async () => {
  for (const [scheme, sender] of [
    ["sr25519", golden.sender_sr25519],
    ["ed25519", golden.sender_ed25519],
  ] as const) {
    const result = await inspectAuth(request({ scheme, sender }), spec);
    assert.equal(result.valid, true);
    assert.equal(result.goldenMatch, true);
    assert.equal(result.bodySha256, golden.body_sha256);
    assert.equal(result.payload.length, 8);
    assert.equal(result.payload[5], golden.nonce);
  }
});

test("any other request is not a vector", async () => {
  for (const changes of [{ body: `${golden.body} ` }, { scheme: "hashed" }, { receiver: "" }]) {
    assert.equal((await inspectAuth(request(changes), spec)).goldenMatch, false);
  }
});

test("a missing receiver is written as a dash", async () => {
  assert.equal((await inspectAuth(request({ receiver: "" }), spec)).payload[7], "-");
});

test("each malformed part is named", async () => {
  for (const [field, changes] of [
    ["method", { method: "post" }],
    ["target", { target: "/a b" }],
    ["target", { target: "generate" }],
    ["nonce", { nonce: "1.7e18" }],
    ["sender", { sender: "" }],
    ["scheme", { scheme: "rsa" }],
  ] as const) {
    const { issues } = await inspectAuth(request(changes), spec);
    assert.deepEqual(issues.map((issue) => issue.field), [field]);
  }
});
