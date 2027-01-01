/// <reference lib="webworker" />
// Runs SubnetReady's own Python in Pyodide. No rule or check is reimplemented here.
import { version } from "pyodide/package.json";
import { steady } from "./steady";
import type { EngineRequest, EngineResponse } from "./types";

const PYTHON = `
import json
from subnetready.domain.forge.booth import Booth
from subnetready.domain.lookup import explain
from subnetready.domain.mcp import check_source, migrate_source

booth = Booth(emit)

def run(kind, text, name, extra):
    if kind == "visit":
        return booth.visit(text, name, extra)
    if kind == "engrave":
        return booth.engrave(float(text))
    if kind == "slip":
        return booth.slip(text)
    if kind == "note":
        return booth.note()
    if kind == "mend":
        return booth.mend()
    if kind == "check":
        return json.dumps(check_source(text, name))
    if kind == "migrate":
        return json.dumps(migrate_source(text, name))
    return json.dumps(explain(text))

run
`;

type Run = (kind: string, text: string, name: string, extra: string) => string;

const post = (message: EngineResponse): void => self.postMessage(message);

/**
 * Start Python, or say why it could not be had. Pyodide keeps a failed download to itself and
 * never finishes, so its downloads go through a `fetch` that tells us instead.
 */
async function start(): Promise<Run> {
  const plain = self.fetch;
  try {
    return await new Promise<Run>((resolve, reject) => {
      const patient = steady(plain);
      self.fetch = async (...request) => {
        try {
          return await patient(...request);
        } catch (error) {
          reject(error);
          return new Promise<Response>(() => undefined); // Nobody is left to read an answer.
        }
      };
      load().then(resolve, reject);
    });
  } catch (error) {
    throw new Error(`Python did not arrive: ${describe(error)}.`);
  } finally {
    self.fetch = plain;
  }
}

async function load(): Promise<Run> {
  const indexURL = `/pyodide/${version}/`;
  const files = fetch("/catalog/engine.json").then((response) => {
    if (!response.ok) throw new Error(`engine.json: HTTP ${response.status}`);
    return response.json() as Promise<Record<string, string>>;
  });
  const { loadPyodide } = await import(/* @vite-ignore */ `${indexURL}pyodide.mjs`);
  const pyodide = await loadPyodide({ indexURL });
  for (const [path, text] of Object.entries(await files)) {
    const full = `/engine/${path}`;
    pyodide.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
    pyodide.FS.writeFile(full, text);
  }
  pyodide.runPython("import sys; sys.path.insert(0, '/engine')");
  pyodide.globals.set("emit", (text: string) => post({ type: "event", event: JSON.parse(text) }));
  return pyodide.runPython(PYTHON) as Run;
}

let ready = start();

ready.then(
  () => post({ type: "ready" }),
  (error: unknown) => post({ type: "failed", error: describe(error) }),
);

// Python runs on the browser's stack here, which is smaller than the command line's.
function describe(error: unknown): string {
  if (error instanceof RangeError) return "This code is nested too deeply to check in a browser.";
  return error instanceof Error ? error.message : String(error);
}

self.addEventListener("message", async (event: MessageEvent<EngineRequest>) => {
  const { id, kind, text, name, extra } = event.data;
  try {
    const run = await ready;
    post({ type: "result", id, value: JSON.parse(run(kind, text, name, extra)) });
  } catch (error) {
    post({ type: "error", id, error: describe(error) });
    // Pyodide calls a stack overflow fatal, so the next request gets a fresh interpreter.
    if (error instanceof RangeError) ready = start();
  }
});
