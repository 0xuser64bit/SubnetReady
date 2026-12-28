# Changelog

The version stays at v0, with no releases, until the hackathon is over. Entries are by date.

## 2026-12-28

Checks against `bittensor` 11.3.18.

### Added

- `explain` knows class members, pallet items and v11's environment variables.
- `mcp --root` and `btauth probe --timeout`.
- Python 3.14 is tested in CI.
- The web page has a real 404, `robots.txt`, a sitemap and link metadata.

### Changed

- **The MCP server only scans projects inside the directory it starts in.** Use `--root`
  to name another one.
- **`btauth probe` can fail miners that passed before.** It sends both copies of a replayed
  request at once, so a slow miner without a nonce store no longer passes because the
  second copy had expired. An inconclusive run exits 2.
- **Mistakes in `[tool.subnetready]` are errors.** Unknown keys and rules used to be ignored.
- `fix` follows `[tool.subnetready]`, as `scan` does.
- GitHub and SARIF reports name files from the repository root, so annotations appear when
  the action checks a subdirectory.

### Fixed

- `fix` could change a version pinned by hash, place an import above a shebang, rewrite
  logging calls when `logging` already meant something else, and print a patch that
  `git apply` refused.
- One rejected rewrite kept `fix` from applying most of the others in the same file.
- Files with thousands of findings took seconds. 8,000 findings: 12.99 s before, 0.31 s after.
- Long expressions, deep nesting, byte order marks and form feeds no longer stop a scan or
  shift its line numbers.
- Narrow v11 version ranges are no longer reported as v10.
- `init` refuses names that would shadow a module the subnet imports.
- The action failed when a report was larger than a job summary allows.
- `btauth payload` accepts every scheme, and reports a line break that would shift the
  signed payload.
- The web page showed old findings while the engine loaded, and forever if it failed.
- Web page: contrast, heading order, layout shift and scrolling at 320 px.

## 2026-12-24

### Added

- `scan` checks v11 code against the API recorded from `bittensor` 11.3.17: names,
  arguments, chain reads, transactions, `btcli` commands and options, missing `await`,
  ignored results and unsafe request signing. 36 rules, up from 13.
- `fix` rewrites mechanical changes and keeps only rewrites that check clean.
- `explain` looks up a v10 or v11 symbol.
- `init` creates a v11 subnet with a signed miner, a validator, tests and a script that
  runs it on a local chain.
- `btauth probe` sends 14 valid, forged and replayed requests to a running miner.
- `mcp` serves lookup, check and migrate to coding agents.
- GitHub Action, pre-commit hook, SARIF, GitHub and Markdown reports, baselines.
- Tests against the real SDK, and a weekly check for SDK changes.
- The web page runs the Python engine in the browser, applies fixes and looks up symbols.

### Changed

- **`scan` exits 1 when it finds a high or critical problem.** Use `--fail-on never` for
  the old behavior.
- Matches come from parsed code, so names in comments, strings and unrelated objects are
  no longer reported.
- Rules `legacy-query-api`, `legacy-get-balance` and `legacy-balance-unit` are now part of
  `legacy-client-method` and `removed-export`; `legacy-result-handling` became
  `ignored-result`.

## Earlier

### Added

- `subnetready scan` / `diagnose`: deterministic v10→v11 migration scanner with
  severity-ranked findings, remediation, and official source links.
- `subnetready doctor [--json]`: machine-readable rule catalog and SDK target.
- `subnetready btauth payload|golden`: btauth/1 payload builder, raw-body SHA-256,
  shape checks, and official golden-vector verification.
- Checked catalogs in `src/subnetready/data/` shared with the web playground.
- Static documentation of `bittensor`'s data (the official guide and the API surface
  of the released wheel).
- Static web playground under `web/` (Vite + TypeScript), deployed at
  https://subnetready.vercel.app — see README. Editorial field-manual design
  with self-hosted fonts (SIL OFL, zero third-party requests): migration
  scanner with line-numbered editor, local file open/drag-drop and Copy JSON;
  btauth/1 inspector across all schemes with golden-vector matching and
  field-level shape issues; severity-filterable rulebook; CLI quickstart; Open
  Graph card.

### Changed

- Capability catalog now marks the doctor and btauth inspector implemented.
- README, architecture, verification and security documentation refreshed for the
  product release.
- Web playground rebuilt from scratch as a warm paper editorial interface
  (Instrument Serif/Sans, IBM Plex Mono) with real interactions, responsive
  layouts down to 390 px, keyboard tabs, and live regions.

### Fixed

- `pinned-v10` now catches every dependency pin below v11 (`bittensor<11`,
  `bittensor==10.2.0`, `bittensor~=10.1`) instead of only `bittensor<10`;
  `bittensor>=11,<12` and `bittensor==11.3.15` stay clean. Covered by tests.
- Scanning a single file path now reports the file name as each finding's
  `source` instead of `.`; covered by a test.

## 0.1.0

- Foundation established: installable package, minimal CLI, reproducible `uv`
  environment, aligned local/CI verification, architecture docs, and verified
  Bittensor v11 references.
