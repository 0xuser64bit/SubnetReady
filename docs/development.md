# Development Workflow

## Prerequisites

- Python 3.10–3.14 (local development uses 3.12 via `.python-version`).
- `uv` — https://docs.astral.sh/uv/
- `make` (standard on macOS/Linux).
- Node.js 22.18 or newer and `npm` only to build or change the web page.

No Bittensor node, wallet, API key or hosted service is needed. Docker is needed only
to run a generated subnet on a local chain.

## First-time setup

```bash
git clone <repository-url>
cd subnetready
uv sync
make check
```

`uv sync` reads `uv.lock` and creates a local `.venv/`; it is ignored by Git.
Never commit `.venv/`, caches, or build artifacts.

The layout and layering rules are in [architecture.md](architecture.md).

## Commands

| Command | Purpose |
| --- | --- |
| `uv sync` | Refresh the environment after dependency changes. |
| `uv run subnetready --help` | Show the CLI commands. |
| `uv run subnetready --version` | Print the installed version. |
| `make format` | Apply Ruff formatting. |
| `make check` | Format check, lint, typecheck, tests, web bundle check, build. |
| `make test-sdk` | Compare the checker with the real `bittensor` package. |
| `make test-browser` | Build the page and use it under its production headers. `BROWSER_ENGINE=firefox` or `webkit` uses another browser. |
| `make surface-check` | Confirm the recorded SDK API matches the pinned release. |
| `make witness` | Register the crew as miners on a local chain and read back who it paid. |
| `make test-starter` | Generate a subnet and run its tests (`LOCALNET=1` for a local chain). |
| `make surface` | Re-record the SDK API and migration guide after changing the pin. |
| `make web-data` | Rebuild the browser bundle after changing `src/` or `data/`. |
| `make portraits` | Sculpt and light the crew's heads again. |
| `make film` | Shoot `demo.mp4` and the preview card. `SCENES="chain dare"` shoots only those. |
| `make clean` | Remove build output and Python test/lint caches. |

## Verification gate

`make check` is the single verification gate, run identically locally and in CI.
It runs, in order:

| Step | Command | What it proves |
| --- | --- | --- |
| Format check | `uv run ruff format --check src tests scripts` | Code matches the configured format. |
| Lint | `uv run ruff check src tests scripts` | No enabled lint violations. |
| Typecheck | `uv run mypy` | Strict type checking passes. |
| Tests | `uv run pytest` | Behavior tests pass, offline. |
| Web bundle | `uv run python scripts/build_web.py --check` | The browser runs this exact engine. |
| Build | `uv build` | sdist and wheel build into `dist/`. |

Run one step with `make format-check`, `make lint`, `make typecheck`, `make test`, `make web-check` or
`make build`.

### In CI

`.github/workflows/verify.yml` runs on every pull request and every push to `main`:

| Job | What it runs |
| --- | --- |
| `verify` | `make check` on Python 3.10, 3.12 and 3.14 |
| `sdk` | `make test-sdk` and `make surface-check` against the pinned `bittensor` |
| `starter` | `make test-starter LOCALNET=1` and `make witness`, with a local Subtensor node |
| `action` | the composite action, on code and tills that should pass and that should fail |
| `web` | `npm test` and the build |
| `browser` | `make test-browser` in Chromium, Firefox and WebKit |

`.github/workflows/sdk-drift.yml` compares the newest SDK release with the recorded surface every week.

To reproduce a matrix leg locally:

```bash
UV_PYTHON=3.10 uv sync --frozen
UV_PYTHON=3.10 make check
```

## Web deployment

The Vercel project `subnetready` is connected to this GitHub repository with
**Root Directory** set to `web` and uses `web/vercel.json`. Pushes to `main`
deploy the static playground. `web/public/catalog/` holds generated files: run
`make web-data` after changing the engine, or `make check` will fail. Vercel sees only
`web/`, so they are committed. The build copies Pyodide out of `node_modules` and fills
the `{{...}}` slots in `index.html` from the catalog.

`npm run preview` does not send the headers from `vercel.json`; `make test-browser` does. It needs
Chromium once:

```bash
uv run --with playwright playwright install chromium
```

`make film` needs `ffmpeg` as well. Whoever installs from the repository downloads the film, so
keep it small, and commit a new one only when the product looks different.

## Versioning

The version is `0` and stays there until the hackathon is over: no bumps, tags, GitHub
releases or PyPI uploads. (`web/package.json` says `0.0.0`, because npm needs three
parts.) Record changes in `CHANGELOG.md` under the date.

## Rolling back

- **Web page:** in Vercel, open Deployments and promote the last good one. Then revert the
  commit on `main`, or the next push deploys the problem again.
- **Action, CLI and MCP server:** they run from this repository, so users of `@main` get
  whatever `main` holds. Revert the commit. A user who cannot wait can pin a commit:
  `uses: 0xuser64bit/SubnetReady@<commit>`, or `git+https://github.com/0xuser64bit/SubnetReady@<commit>`.

## Changing a dependency

1. Use `uv add <package>` for a runtime dependency or
   `uv add --group dev <package>` for a dev dependency.
2. Update `docs/architecture.md` if the dependency changes the architecture or
   layer rules, and record non-obvious decisions there.
3. If it is a Bittensor/SDK dependency, verify v11 facts from primary sources in
   [bittensor-references.md](bittensor-references.md) and update it.
4. Commit `pyproject.toml` and `uv.lock` together.

## Adding or changing a command

1. Implement pure logic in `domain/` first.
2. Put external I/O in `integrations/` or `infrastructure/`.
3. Add a thin CLI command in `cli/commands/`.
4. Write behavior tests; never mock a real Bittensor call as proof.
5. Update architecture, references and other affected documentation as needed.

## Local chain testing

Generate a subnet, run its tests, and optionally run it against a local Subtensor
node:

```bash
docker run --rm -d --name subtensor -p 9944:9944 ghcr.io/raofoundation/subtensor-localnet:testnet
make test-starter LOCALNET=1
```

The generated `scripts/localnet.py` refuses any network other than a local one.

`make witness` uses the same node. It registers Oda and the seven forgers as miners, lets the
validator score them with two different files, and reads the incentive back from the chain. It takes
about two minutes. `make witness OUT=web/public/catalog/chain.json` updates what the page shows.

## Verifying the distributable

Build into an empty `dist/`, so the pattern matches one wheel, and use it in a clean
environment:

```bash
make clean build
uvx --from dist/subnetready-*.whl subnetready scan src
```

## Smoke checks

Beyond `make check`, verify the shipped behavior directly:

```bash
uv run subnetready doctor --json
uv run subnetready scan .                   # expects zero findings on this repo
uv run subnetready btauth golden --scheme ed25519
cd web && npm ci && npm test && npm run build
```

The golden command must show body hash
`341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc` and
`Golden vector match: yes`.
