import assert from "node:assert/strict";
import { test } from "node:test";

import { steady } from "../src/steady.ts";

const patience = { waits: [1, 1, 1], silence: 30 };

/** A host that plays one scene for each request, and the last one from then on. */
function host(...scenes: ((signal: AbortSignal) => Promise<Response>)[]) {
  const calls = { count: 0 };
  const get = ((_: unknown, init?: RequestInit) => {
    const scene = scenes[Math.min(calls.count, scenes.length - 1)]!;
    calls.count += 1;
    return scene(init!.signal!);
  }) as typeof fetch;
  return { calls, get };
}

const cut = () => Promise.reject(new TypeError("Failed to fetch"));
const fine = () =>
  Promise.resolve(new Response("all of it", { headers: { "content-type": "application/wasm" } }));
const status = (code: number) => () => Promise.resolve(new Response("no", { status: code }));

/** Sends half of the file, and then either fails or says nothing more. */
const half = (then: "cut" | "silence") => (signal: AbortSignal) =>
  Promise.resolve(
    new Response(
      new ReadableStream({
        start(stream) {
          stream.enqueue(new TextEncoder().encode("all"));
          if (then === "cut") setTimeout(() => stream.error(new TypeError("network error")), 1);
          signal.addEventListener("abort", () => stream.error(signal.reason));
        },
      }),
    ),
  );

test("a file arrives although the connection was cut, before or during it", async () => {
  const { calls, get } = host(cut, half("cut"), status(503), fine);
  const response = await steady(get, patience)("/python.wasm");
  assert.equal(await response.text(), "all of it");
  assert.equal(response.headers.get("content-type"), "application/wasm");
  assert.equal(calls.count, 4);
});

test("a connection that goes silent is tried again", async () => {
  const { calls, get } = host(half("silence"), fine);
  assert.equal(await (await steady(get, patience)("/python.wasm")).text(), "all of it");
  assert.equal(calls.count, 2);
});

test("it gives up in the end, and says why", async () => {
  const { calls, get } = host(cut);
  await assert.rejects(steady(get, patience)("/python.wasm"), /Failed to fetch/);
  assert.equal(calls.count, 4);
});

test("a file that does not exist is not asked for twice", async () => {
  const { calls, get } = host(status(404));
  assert.equal((await steady(get, patience)("/python.wasm")).status, 404);
  assert.equal(calls.count, 1);
});
