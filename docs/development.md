# Development Workflow

## Prerequisites

- Python 3.10–3.14 (local development uses 3.12 via `.python-version`).
- `uv` — https://docs.astral.sh/uv/
- `make` (standard on macOS/Linux).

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

## Daily commands

```bash
uv sync   # refresh environment after dependency changes
uv run subnetready --help
uv run subnetready --version
make format            # apply Ruff formatting
make check             # format, lint, types, tests, web bundle, build (the gate)
make test-sdk          # compare the checker with the real bittensor package
make test-starter      # generate a subnet and run its tests (LOCALNET=1 for a chain)
make surface           # rebuild the recorded SDK API and migration guide
make web-data          # rebuild the browser bundle after changing src/ or data/
make clean             # remove caches and build artifacts
```

## Web deployment

The Vercel project `subnetready` is connected to this GitHub repository with
**Root Directory** set to `web` and uses `web/vercel.json`. Pushes to `main`
deploy the static playground. `web/public/catalog/` holds generated files: run
`make web-data` after changing the engine, or `make check` will fail. Vercel sees only
`web/`, so they are committed. The build copies Pyodide out of `node_modules`.

## Adding or changing a dependency

1. Use `uv add <package>` for a runtime dependency or
   `uv add --group dev <package>` for a dev dependency.
2. Record the reason in the relevant ADR (`docs/decisions/`).
3. Update `docs/architecture.md` if the dependency changes the architecture or
   layer rules, and record non-obvious decisions there.
4. If it is a Bittensor/SDK dependency, verify v11 facts from primary sources
   and update `docs/bittensor-references.md` first.
5. Commit `pyproject.toml` and `uv.lock` together.

## Adding a capability

1. Add the capability entry to `domain/capabilities.py` and mark it implemented
   only when real behavior exists.
2. Implement pure logic in `domain/` first.
3. Put external I/O in `integrations/` or `infrastructure/`.
4. Add a thin CLI command in `cli/commands/`.
5. Write behavior tests; never mock a real Bittensor call as proof.
6. Update architecture, references and other affected documentation as needed.

