# Changelog

The version stays at v0, with no releases, until the hackathon is over. Entries are by date.

## 2027-01-02

### Fixed

- The page tries again when the connection is cut while Python is on its way, and says so when it
  gives up. It used to wait for ever.
- An early click on a dare link robs the dare, and not our sample.
- `forge` sees a repair that comes within a second of the last run, and leaves no bytecode in your
  project.

## 2027-01-01

Seven forgers moved in. SubnetReady used to ask whether v11 code is real. Now it also asks whether
the work is.

### Added

- **`subnetready forge`** hands your scoring function fake answers until something pays, and reports
  each one with the line that decided, advice, and a failing test. It runs the file you name with
  your project's own Python.
  - `--draft` writes the file it needs around a validator you already have.
  - `--write-tests`, `--forger`, `--minutes`, `--allow`, `--tolerate`, `--note`, `--summary` and
    `--errors-score-zero`.
  - `[tool.subnetready.forge]` in `pyproject.toml`, and a pre-commit hook, `subnetready-forge`.
- The GitHub Action has an input `till`, which sends the crew on every pull request.
- A banknote made from your code. Its value is the share of pay that buys real work. It is printed
  as SVG, on the page, and in terminals with enough colours.
- The page is new. It runs the crew on samples or your own code, and you can dare somebody to rob
  your scoring with a link.
- The fourteen requests of `btauth probe` are fourteen letters on the page: pick the three you would
  answer.
- `make witness` registers the forgers on a local chain and reads back whom it paid.
- `make test-browser` uses the built page in a real browser, and `make film` shoots the demo.

### Changed

- New subnets from `init` come with the crew in their tests, settings and CI.
- The MCP server tells agents how to test a scoring function. It does not run one.

### Fixed

- **In subnets made by `init`, one miner could end the round for everybody.** An odd answer that
  made the scoring raise stopped the validator, a `NaN` stayed in the moving average for good, and
  an endless or enormous answer was read to the end. If you made a subnet before this date, make a
  new one and take `ask`, `grade` and `challenge` from its `validator.py`.
- The page ignored clicks that came before its files had arrived, and could not recover from a
  failed download.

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
