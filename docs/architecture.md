# Architecture

SubnetReady is a Python library, a CLI, an MCP server, a GitHub Action and a static web
page. All five run the same pure engine over the same recorded data. There is no server,
database or background service.

```
CLI · MCP · Action · web worker      presentation
        │
        ▼
domain/                              pure: text in, findings out
        ▲
        │
infrastructure/ · integrations/      files · HTTP and the real SDK
```

## How a check works

1. `scripts/build_surface.py` imports the released v11 package (and reads v10's source)
   and records what exists: exports, client namespaces, signatures, chain reads,
   transactions, storage items, environment variables and the `btcli` command tree. The
   result is `data/sdk-surface.json`.
2. `scripts/build_guide.py` parses the official migration guide into
   `data/guide.json`, so replacements are quoted from the source.
3. `domain/pyscan.py` parses Python with `ast`, resolves imports and aliases, follows
   the types of clients, wallets and results through the file, and compares each
   reference with the surface. `domain/textscan.py` does the same for dependency pins,
   environment variables and `btcli` commands in other files.
4. `domain/rules.py` joins both and attaches the rule text from `data/rules.json`.
5. `domain/fix.py` applies the edits attached to findings, then parses and checks the
   result again. An edit that breaks the file or adds a finding is dropped.

A name that is in neither SDK is reported only when the object is known to come from
Bittensor. When that is a guess, the finding says `likely`.

## Layout

```
src/subnetready/
├── cli/commands/     scan, fix, explain, doctor, init, mcp, btauth, probe
├── domain/           pyscan, textscan, rules, fix, lookup, report, mcp, probe,
│                     auth, surface, catalog, models, text, version
├── infrastructure/   scan (walk and read files), scaffold (write a new subnet)
├── integrations/     btauth_probe (HTTP requests signed by the real SDK)
├── data/             rules, migrations, guide, sdk-surface, auth-spec (JSON)
└── templates/subnet/ files written by `subnetready init`
scripts/              build_surface, build_guide, build_web, evidence
tests/                offline tests; tests/sdk/ needs the real package
web/                  static page; runs the engine in Pyodide
action.yml            GitHub Action
```

## Layering rules

| Layer | May import | Must not import |
| --- | --- | --- |
| `domain` | standard library | anything else in the package, third-party code; no file or network I/O |
| `infrastructure` | domain | cli |
| `integrations` | domain, and `bittensor` lazily inside functions | cli |
| `cli` | all of the above, Typer, Rich | `bittensor` |

`domain` reads its own packaged JSON through `importlib.resources`; that is the only
exception to "no I/O". `tests/test_imports.py` enforces the boundaries.

## Where a change is risky

- `domain/pyscan.py` infers types for every check. A wrong inference is a false positive
  in somebody's CI. Run `make test-sdk` and `scripts/evidence.py`, and explain any change
  in the totals.
- `domain/fix.py` edits other people's code. It keeps a rewrite only after checking the
  result again; do not add a path around `_acceptable`.
- `infrastructure/scan.py` decides what is read and written. `fix --write` must never
  leave the project or touch an environment.
- `integrations/btauth_probe.py` and `domain/probe.py` judge security. A case that could
  not be tested must come out as unknown, never as a pass.
- `data/sdk-surface.json` is generated. Never edit it by hand.

## Design constraints

- Supports Python `>=3.10,<3.15`; local development uses 3.12. Packaging uses `uv`,
  `uv_build` and the `src/` layout, with `uv.lock` committed. Runtime dependencies stay
  minimal: Typer, Rich (and `tomli` below 3.11). Dev tooling is pytest, Ruff, mypy and
  types-click.
- `bittensor` is never required to install or run the checker. Only `btauth probe`
  uses it, through the optional `live` extra, imported inside functions in
  `integrations/`. A separate `sdk` dependency group pins the recorded release for differential
  tests and surface generation.
- The recorded surface is generated from the released wheel by `make surface`; the
  checker knows one SDK release at a time. `.github/workflows/sdk-drift.yml` reports
  when a new release changes the recorded API.
- Docker is needed only for the generated subnet's local chain script and the
  `starter` CI job. No Dockerfile is shipped.
- `subnetready mcp` implements the needed JSON-RPC stdio methods directly with the
  standard library, so the server adds no dependencies. It is read-only and confined
  to the directory it starts in, or the one given with `--root`.
- The composite GitHub Action runs this repository at the version the calling workflow
  names, passes inputs through environment variables, and needs only `contents: read`.

## Security model

- `scan`, `fix`, `explain`, `doctor` and `mcp` read files and package data only: no
  network, no wallet and no `bittensor` import. The scanner parses with `ast` and never
  executes the target project.
- `btauth payload` and `btauth golden` build and compare the documented eight-line
  payload. They do not verify signatures; server-side verification belongs to
  `bt.http_auth.verify`, hashing the raw received bytes and pinning the sender's trusted
  crypto scheme from configuration. Golden vectors are pinned from the official guide
  in `data/auth-spec.json`.
- `btauth probe` is the only live command. It contacts only the given URL, signs with a
  throwaway key unless the user names a wallet, never prints keys or signatures, and is
  meant only for miners the operator runs.
- The generated local chain script refuses any non-local network and uses development
  keys that exist only there.
- The web page runs the packaged engine in Pyodide under a content security policy that
  allows its own origin only, and escapes everything rendered from pasted code.

## Web page

`make web-data` writes the engine's source and data into `web/public/catalog/`. A web
worker loads them into Pyodide and calls the same functions the MCP server uses, so the
page cannot disagree with the CLI. `make check` fails if the bundle is stale. Example
results are precomputed, so the page is useful before Python has loaded.

The btauth inspector is the exception: `web/src/auth.ts` builds the payload in TypeScript,
and `web/tests/auth.test.ts` holds it to the published vectors.

## Adding a rule

1. Add the entry to `data/rules.json`, with an official source and an `example` that
   triggers it. A test requires every example to produce its own rule.
2. Emit it from `pyscan.py` or `textscan.py`.
3. If the change is mechanical, attach an edit.
4. Add a clean counterexample to the tests.
5. Run `make web-data`, `make check` and `make test-sdk`.

## Following a new SDK release

The weekly *SDK drift* workflow fails when a release changes the recorded API, and
lists the changes.

1. Change the pin in the `sdk` dependency group and run `uv lock`.
2. Run `make surface`, then `make test-sdk`.
3. Put the new version in `README.md` and `web/index.html`; tests name them if they are stale.
4. Run `uv run python scripts/evidence.py > docs/evidence/public-subnets.md` and update
   the totals in `docs/evidence.md`.
5. Run `make web-data` and `make check`.

Verified v11 facts and primary-source URLs are recorded in
[bittensor-references.md](bittensor-references.md).
