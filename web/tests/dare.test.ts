// A link is written by somebody else, so it may contain anything.
import assert from "node:assert/strict";
import { test } from "node:test";
import { deflateRawSync } from "node:zlib";
import { packDare, unpackDare } from "../src/dare.ts";

const link = (value: string | Buffer): string => `#dare=${deflateRawSync(value).toString("base64url")}`;

test("a till survives the trip", async () => {
  const dare = { name: "summary.py", text: "def score(a, b):\n    return 'é✓' == b\n" };
  const hash = await packDare(dare);
  assert.match(hash!, /^#dare=[\w-]+$/);
  assert.deepEqual(await unpackDare(hash!), dare);
});

test("a till that would not fit in a chat message is refused", async () => {
  const noise = Array.from({ length: 30_000 }, (_, i) => String.fromCharCode(33 + ((i * 7919) % 90) + (i % 3))).join("");
  const random = Array.from(crypto.getRandomValues(new Uint8Array(30_000)), (n) => n.toString(36)).join("");
  assert.equal(await packDare({ name: "a.py", text: noise + random }), null);
});

test("damaged and hostile links are not tills", async () => {
  for (const hash of [
    "",
    "#top",
    "#dare=",
    "#dare=%%%",
    "#dare=AAAA",
    link("not json"),
    link('["only a name"]'),
    link('["a.py", 3]'),
    link('{"name":"a.py"}'),
    link(Buffer.from([0xff, 0xfe, 0xfd])),
    link(JSON.stringify(["a.py", "x".repeat(50_000_000)])),
  ]) {
    assert.equal(await unpackDare(hash), null, hash.slice(0, 40));
  }
});

test("a file name from a link is only ever a file name", async () => {
  for (const name of ["../../x.py", "<img src=x>.py", "a b.py", "a.sh", ""]) {
    assert.equal((await unpackDare(link(JSON.stringify([name, "x"]))))?.name, "task.py");
  }
});
