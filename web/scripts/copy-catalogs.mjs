// Keep the web catalogs in sync with the Python package's checked data files.
// Locally the source tree is available; Vercel uploads only `web/`, so the
// committed copies in public/catalog are used there.
import { existsSync, mkdirSync, copyFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const targetDir = resolve(here, "..", "public", "catalog");
const sourceDir = resolve(here, "..", "..", "src", "subnetready", "data");

mkdirSync(targetDir, { recursive: true });

for (const name of ["rules.json", "auth-spec.json"]) {
  const source = resolve(sourceDir, name);
  const target = resolve(targetDir, name);
  if (existsSync(source)) {
    copyFileSync(source, target);
  } else if (!existsSync(target)) {
    throw new Error(`Missing catalog: ${name} (neither source nor committed copy exists)`);
  }
}

console.log(`Catalogs ready in ${targetDir}`);
