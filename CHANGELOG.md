# Changelog

The version stays at v0, with no releases, until the hackathon is over. Entries are by date.

## 2027-01-02

### Added

- **`forge --mend`** writes checks in front of your scoring function and sends the crew back in. It
  shows a diff, what the note was worth before and after, and whose holes are left for you.
  `--write` changes the file. On the page it is a button, and it can be undone.
- **The crew comes back together** when a scorer compares miners with each other: two, three or five
  send one story. `get_rewards(query, responses)` is found by its name.
- A sample on the page, **Votes**, which pays nobody alone and pays a crowd.
- CI uses the page in Chromium, Firefox and WebKit.
- `init --refresh-localnet` gives a subnet made earlier the current `scripts/localnet.py`, and keeps
  the old one beside it.

### Changed

- The page lines up at every width from 320 to 2560 pixels, and with text at twice its size.
- Burr can copy the words of a question that change, and not only the whole question.

### Fixed

- Scorers that compare miners were given one answer at a time, so the result meant nothing. Every
  answer now stands in a room with honest miners.
- Burr tries single letters of real answers. He used to miss some scorers that pay for a fragment.
- A file that starts with a byte order mark can be read, and scores may come from a generator.
- The page tries again when the connection is cut while Python is on its way, and says so when it
  gives up. It used to wait for ever.
- An early click on a dare link robs the dare, and not our sample.
- The generated `scripts/localnet.py` no longer needs luck to turn commit-reveal off. A local chain
  takes an owner's change in one block out of ten, and sometimes two minutes of tries missed it.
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

The first version: `scan`, `doctor`, `btauth payload` and `golden`, the recorded SDK API, and a page
with the scanner and the btauth inspector.
