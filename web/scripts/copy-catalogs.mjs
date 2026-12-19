// Copy the checked Python package catalogs into Vite's static public dir so
// the web playground and the CLI share one source of truth.
import { mkdirSync, copyFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, "..", "..");
const targetDir = resolve(here, "..", "public", "catalog");

mkdirSync(targetDir, { recursive: true });
for (const name of ["rules.json", "auth-spec.json"]) {
  copyFileSync(
    resolve(repoRoot, "src", "subnetready", "data", name),
    resolve(targetDir, name),
  );
}
console.log(`Copied catalogs to ${targetDir}`);
