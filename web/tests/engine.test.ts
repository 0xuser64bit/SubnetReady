// The page must never wait forever, or keep a result it can no longer replace.
import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";
import { Engine } from "../src/engine.ts";

type Listener = (event: unknown) => void;

class FakeWorker {
  static last: FakeWorker;
  readonly sent: { id: number; kind: string }[] = [];
  private readonly listeners = new Map<string, Listener>();

  constructor() {
    FakeWorker.last = this;
  }
  addEventListener(type: string, listener: Listener): void {
    this.listeners.set(type, listener);
  }
  postMessage(message: { id: number; kind: string }): void {
    this.sent.push(message);
  }
  terminated = false;
  terminate(): void {
    this.terminated = true;
  }
  emit(type: string, event: unknown): void {
    this.listeners.get(type)?.(event);
  }
}

let engine: Engine;
let worker: FakeWorker;
let heard: unknown[];

beforeEach(() => {
  Object.assign(globalThis, { Worker: FakeWorker });
  heard = [];
  engine = new Engine((event) => heard.push(event));
  engine.ready.catch(() => undefined);
  worker = FakeWorker.last;
});

test("answers reach the call that asked", async () => {
  const first = engine.explain("a");
  const second = engine.explain("b");
  const [a, b] = worker.sent;
  worker.emit("message", { data: { type: "result", id: b!.id, value: "second" } });
  worker.emit("message", { data: { type: "result", id: a!.id, value: "first" } });
  assert.deepEqual(await Promise.all([first, second]), ["first", "second"]);
});

test("a failed check does not make the engine unavailable", async () => {
  const check = engine.check("x", "x.py");
  worker.emit("message", { data: { type: "error", id: worker.sent[0]!.id, error: "too deep" } });
  await assert.rejects(check, /too deep/);
  assert.equal(engine.unavailable, false);
});

for (const [name, type, event, reason] of [
  ["Python does not start", "message", { data: { type: "failed", error: "HTTP 503" } }, /HTTP 503/],
  ["the script does not load", "error", { message: "" }, /did not load/],
] as const) {
  test(`waiting and later calls fail when ${name}`, async () => {
    const waiting = engine.check("x", "x.py");
    worker.emit(type, event);
    await assert.rejects(waiting, reason);
    await assert.rejects(engine.explain("y"), reason);
    await assert.rejects(engine.ready, reason);
    assert.equal(engine.unavailable, true);
    assert.equal(worker.sent.length, 1);
  });
}

test("a visit is heard while it goes on, and answered when it ends", async () => {
  const visit = engine.visit("code", "task.py", { "an empty string": 10 });
  const request = worker.sent[0] as unknown as Record<string, unknown>;
  assert.equal(request.extra, '{"an empty string":10}');
  worker.emit("message", { data: { type: "event", event: { type: "window", forger: "blank" } } });
  worker.emit("message", { data: { type: "result", id: request.id, value: { failed: "no" } } });
  assert.deepEqual(await visit, { failed: "no" });
  assert.deepEqual(heard, [{ type: "window", forger: "blank" }]);
});

test("stopping a frozen visit ends the worker and says why", async () => {
  const visit = engine.visit("while True: pass", "task.py");
  engine.stop("never came back");
  await assert.rejects(visit, /never came back/);
  assert.equal(worker.terminated, true);
  assert.equal(engine.unavailable, true);
});
