# CLAUDE.md — SubnetReady

## Identity

SubnetReady is a Python-first, CLI-oriented developer infrastructure toolkit
for the **Bittensor SDK v11**. It ships two implemented capabilities — the
v10→v11 migration doctor and the btauth/1 payload inspector — as a CLI and a
static web playground. The subnet starter, localnet integration, and CI checks
remain planned.

Built for the 2026 Bittensor Global Hackathon (Developer Tools track).
Solo-founder, open-source, local-first. $0 additional infrastructure or API
spend. Minimal dependencies. Actual v11 compatibility, never v10 assumptions.

## Architecture (read `docs/architecture.md` for detail)

```
CLI (Typer/Rich)  →  Domain (pure)  →  Integrations / Infrastructure (I/O)
src/subnetready/{cli,domain,integrations,infrastructure}/
```

- `cli/` — Typer app, `scan`/`doctor`/`btauth` commands, version callback.
- `domain/` — pure functions; **no** I/O, SDK, Typer, or Rich imports.
- `data/` — checked JSON catalogs (rules + btauth spec/golden vectors). One source of truth.
- `integrations/` — reserved for Bittensor/HTTP adapters (no SDK dependency now).
- `infrastructure/` — filesystem scanner and catalog loading (all I/O here).
- `web/` — static Vite + TypeScript playground consuming the same catalogs.
- `pyproject.toml` holds all config. `uv.lock` is committed; `.venv/` is not.

## Commands

```bash
uv sync --all-groups                  # install / refresh environment
uv run subnetready --help             # CLI help
uv run subnetready doctor --json      # rule catalog (for agents/CI)
uv run subnetready scan PATH --json   # migration findings
uv run subnetready btauth golden      # official golden vector
make check                            # format-check + lint + typecheck + test + build
make format                           # apply Ruff formatting
make test                             # pytest only
cd web && npm install && npm run build # static playground build
uv build                              # sdist + wheel into dist/
```

`make check` is the single verification gate; CI runs the same command on
Python 3.10 and 3.12. Never claim success without running it.

## Conventions

- Python `>=3.10,<3.15`; local `.python-version` is 3.12.
- Runtime deps: Typer, Rich only. No `bittensor` dependency in the foundation.
- Dev deps: pytest, Ruff, mypy, types-click.
- Small, cohesive modules; explicit types; deterministic behavior.
- Conventional commits (`docs:`, `build:`, `test:`, `ci:`, `chore(ai):`).
- One coherent change per commit; inspect `git diff --cached` before committing.
- TDD for non-trivial behavior; tests verify actual behavior.

## Critical rules

1. **Honest scope.** Doctor and btauth payload inspector are implemented; the
   subnet starter, localnet integration, and CI checks are planned data only.
   Do not claim a capability is real without tests and documentation.
2. **No fake integrations.** Never mock a real Bittensor call and claim it
   works. No `bittensor` import in this package. The btauth tool inspects bytes
   only; signature verification belongs to `bt.http_auth.verify` server-side.
3. **No secrets or mainnet.** Never expose seed phrases, private keys, wallet
   passwords, signatures, or perform mainnet transactions. The CLI reads no
   wallets and makes no network calls.
4. **Verify v11 facts at primary sources.** Fetch `bittensor.com/docs` and PyPI;
   inspect installed SDK interfaces. Never rely on model memory or v10 tutorials.
   Update `docs/bittensor-references.md` when facts change.
5. **Keep context synchronized.** When code, dependencies, versions, or
   architecture change, update `CLAUDE.md`, `docs/architecture.md`, the relevant
   ADR, and capability catalog in the same commit (`project-context-maintenance`).
6. **Alignment.** `domain/` never imports outward. External I/O lives only in
   `integrations/` or `infrastructure/`. Web and CLI share `data/` catalogs;
   never duplicate rule text.
7. **Golden vectors.** btauth behavior is pinned to the official guide's test
   vectors in `data/auth-spec.json`; update from the primary source, never from
   memory.

## Where to learn more (do not duplicate here)

- `docs/product-brief.md` — scope and planned capabilities.
- `docs/architecture.md` — layers and extension rules.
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
