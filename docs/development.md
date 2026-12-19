# Development Workflow

## Prerequisites

- Python 3.10–3.14 (local development uses 3.12 via `.python-version`).
- `uv` — https://docs.astral.sh/uv/
- `make` (standard on macOS/Linux).

No Bittensor node, wallet, API key, or hosted service is needed for foundation
development.

## First-time setup

```bash
git clone <repository-url>
cd subnetready
uv sync --all-groups
make check
```

`uv sync` reads `uv.lock` and creates a local `.venv/`; it is ignored by Git.
Never commit `.venv/`, caches, or build artifacts.

## Project structure tour

```
src/subnetready/
  __init__.py            # __version__
  __main__.py            # python -m subnetready
  cli/app.py             # Typer app, version, diagnose placeholder
  domain/version.py      # version resolution (pure)
  domain/capabilities.py # planned capability catalog (data)
  integrations/          # reserved boundary for Bittensor/HTTP adapters
  infrastructure/        # reserved boundary for FS/subprocess/CI adapters
tests/                   # behavior-focused tests
docs/                    # brief, architecture, ADRs, references, principles
.claude/                 # Claude Code context, rules, skills, hook
```

Dependency direction: `cli → domain`; only `integrations`/`infrastructure` may
touch external systems. Domain code imports stdlib only.

## Daily commands

```bash
uv sync --all-groups   # refresh environment after dependency changes
uv run subnetready --help
uv run subnetready --version
make format            # apply Ruff formatting to src/ and tests/
make test              # pytest
make lint              # Ruff check
make typecheck         # mypy
make check             # all of the above + build (the verification gate)
make clean             # remove caches and build artifacts
```

## Web deployment

The Vercel project `subnetready` is connected to this GitHub repository with
**Root Directory** set to `web` and uses `web/vercel.json`. Pushes to `main`
deploy the static playground. The checked catalogs under
`web/public/catalog/` are committed copies of `src/subnetready/data/*.json`;
the build script refreshes them locally when the Python source tree is present
and uses the committed copies in Vercel's isolated build.

## Adding or changing a dependency

1. Use `uv add <package>` for a runtime dependency or
   `uv add --group dev <package>` for a dev dependency.
2. Record the reason in the relevant ADR (`docs/decisions/`).
3. Update `CLAUDE.md` conventions and `docs/architecture.md` if the dependency
   changes the architecture or layer rules.
4. If it is a Bittensor/SDK dependency, first apply the
   `bittensor-v11-engineering` skill and supersede ADR-0006.
5. Commit `pyproject.toml` and `uv.lock` together.

## Adding a capability

1. Add the capability entry to `domain/capabilities.py` and mark it implemented
   only when real behavior exists.
2. Implement pure logic in `domain/` first.
3. Put external I/O in `integrations/` or `infrastructure/`.
4. Add a thin CLI command in `cli/app.py`.
5. Write behavior tests; never mock a real Bittensor call as proof.
6. Update architecture, ADRs, `CLAUDE.md`, and references as needed using the
   `project-context-maintenance` skill.

## Claude Code integration

- `CLAUDE.md` is loaded every session; keep it short and current.
- `.claude/rules/` files load contextually by path.
- `/bittensor-v11-engineering` — verify current SDK work against primary sources.
- `/project-context-maintenance` — sync docs/context after changes.
- One `PostToolUse` hook formats changed Python files with Ruff when available;
  it is not a verification gate. `make check` remains authoritative.
