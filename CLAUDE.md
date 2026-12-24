# CLAUDE.md — SubnetReady

## Identity

SubnetReady moves Bittensor subnets to **SDK v11** and checks that v11 code matches the
released package. Position: *migrate → verify → prove*. It ships as a CLI, an MCP server,
a GitHub Action and a web page, all running one pure Python engine.

Built for the 2026 Bittensor Global Hackathon (Developer Tools track).
Solo-founder, open-source, local-first. $0 additional infrastructure or API
spend. Minimal dependencies. Actual v11 compatibility, never v10 assumptions.

## Architecture (read `docs/architecture.md` for detail)

```
CLI · MCP · Action · web worker  →  Domain (pure)  ←  Infrastructure / Integrations (I/O)
src/subnetready/{cli,domain,integrations,infrastructure,data,templates}/
```

- `domain/` — pure: `pyscan` (AST), `textscan` (pins, env, btcli), `rules`, `fix`,
  `lookup`, `report`, `mcp`, `probe`, `auth`. Standard library only.
- `data/` — `sdk-surface.json` and `guide.json` are **generated** from the real package
  and official guide (`make surface`); `rules.json` and `migrations.json` are written by hand.
- `infrastructure/` — reads projects, writes new ones. `integrations/` — live probe, lazy SDK.
- `templates/subnet/` — what `subnetready init` writes.
- `web/` — static page running the engine in Pyodide; `web/public/catalog/` is generated
  (`make web-data`).
- `pyproject.toml` holds all config. `uv.lock` is committed; `.venv/` is not.

## Commands

```bash
uv sync                               # install / refresh environment
uv run subnetready scan PATH          # findings; exit 1 at --fail-on (default high)
uv run subnetready fix PATH           # diff of mechanical rewrites (--write applies)
uv run subnetready explain SYMBOL     # does it exist in v11, and how is it called
make check                            # format, lint, types, tests, web bundle, build
make test-sdk                         # compare the checker with the real bittensor
make test-starter LOCALNET=1          # generated subnet on a local chain (needs Docker)
make surface                          # re-record the SDK after changing its pin
make web-data                         # after changing src/ or data/, or make check fails
```

`make check` is the single verification gate; CI runs the same command on
Python 3.10 and 3.12. Never claim success without running it.

## Conventions

- Python `>=3.10,<3.15`; local `.python-version` is 3.12.
- Runtime deps: Typer, Rich (and tomli below 3.11). `bittensor` only in the `live` extra
  and the `sdk` dependency group.
- Dev deps: pytest, Ruff, mypy, types-click.
- Small, cohesive modules; explicit types; deterministic behavior.
- Conventional commits (`docs:`, `build:`, `test:`, `ci:`, `chore(ai):`).
- One coherent change per commit; inspect `git diff --cached` before committing.
- TDD for non-trivial behavior; tests verify actual behavior.

## Critical rules

1. **Honest scope.** Do not claim a capability without tests and documentation. Numbers
   in docs come from `docs/evidence.md`, which can be regenerated.
2. **No fake integrations.** Never mock a real Bittensor call and claim it works. Import
   `bittensor` only inside functions in `integrations/`. Signature verification belongs to
   `bt.http_auth.verify`.
3. **No secrets or mainnet.** Never expose seed phrases, private keys, wallet passwords or
   signatures, or perform mainnet transactions. The CLI makes no network call and opens no
   wallet, except `btauth probe`, which does so only as told (ADR-0011).
4. **Verify v11 facts at primary sources.** Fetch `bittensor.com/docs` and PyPI;
   run `subnetready explain` or inspect the installed SDK. Never rely on model memory or v10 tutorials.
   Update `docs/bittensor-references.md` when facts change.
5. **Keep context synchronized.** When code, dependencies, versions, or
   architecture change, update `CLAUDE.md`, `docs/architecture.md`, the relevant
   ADR, and capability catalog in the same commit (`project-context-maintenance`).
6. **Alignment.** `domain/` never imports outward. Never reimplement a check in the web
   page or duplicate rule text; `rules.json` is the only copy.
7. **Golden vectors.** btauth behavior is pinned to the official guide's test
   vectors in `data/auth-spec.json`; update from the primary source, never from
   memory.

## Where to learn more (do not duplicate here)

- `docs/product-brief.md` — scope and position.
- `docs/architecture.md` — how a check works, layers, adding a rule, new SDK releases.
- `docs/evidence.md` — what was measured and how to repeat it.
- `docs/decisions/` — architecture decision records (start at 0001).
- `docs/bittensor-references.md` — verified v11 API facts and URLs.
- `docs/security-and-testing-principles.md` — security/testing rules.
- `docs/development.md` — local setup and dependency changes.
- `docs/verification.md` — exact local/CI commands.
- `CONTRIBUTING.md` — commit and review expectations.

## Skills and rules

- `.claude/skills/bittensor-v11-engineering/` — use for any Bittensor SDK work.
- `.claude/skills/project-context-maintenance/` — use after code/architecture changes.
- `.claude/rules/` — contextual Python, testing, and security instructions.
- One deterministic hook formats changed Python files with Ruff; it is not a
  verification gate. `make check` remains authoritative.

## Definition of done

A change is complete only when `make check` passes, the diff is reviewed, and
documentation/context affected by the change is updated in the same commit.
