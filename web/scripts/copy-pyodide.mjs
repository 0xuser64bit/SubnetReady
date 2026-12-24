// Self-host the Python runtime, so the playground makes no third-party request.
import { copyFileSync, mkdirSync, readFileSync, rmSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const source = resolve(root, "node_modules", "pyodide");
const { version } = JSON.parse(readFileSync(resolve(source, "package.json"), "utf8"));
const target = resolve(root, "public", "pyodide", version);

rmSync(resolve(root, "public", "pyodide"), { recursive: true, force: true });
mkdirSync(target, { recursive: true });
for (const name of [
  "pyodide.mjs",
  "pyodide.asm.mjs",
  "pyodide.asm.wasm",
  "python_stdlib.zip",
  "pyodide-lock.json",
]) {
  copyFileSync(resolve(source, name), resolve(target, name));
}
console.log(`Pyodide ${version} ready`);
