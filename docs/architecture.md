# Architecture Overview

## Purpose

This document is the map a new engineer or AI agent reads first. It describes
the current product architecture. Two capabilities are implemented (migration
doctor and btauth/1 payload inspector); the rest remain planned data in
`domain/capabilities.py`.

## System shape

SubnetReady is a Python library plus a CLI and a static web playground. There
is no server, no database, and no background service. The CLI is the primary
automation interface; every capability is also reachable as a pure Python
function so it can be tested and reused from scripts or GitHub Actions. The web
playground is a client-side view of the same checked JSON catalogs.

```
┌──────────────────────────────────────────────┐
│ CLI (Typer + Rich)   subnetready.cli         │  argument parsing, output
├──────────────────────────────────────────────┤
│ Domain               subnetready.domain     │  pure logic, no I/O, no SDK
├──────────────────────────────────────────────┤
│ Integrations         subnetready.integrations│  Bittensor / HTTP adapters
│ Infrastructure       subnetready.infrastructure│ filesystem, subprocess, CI
└──────────────────────────────────────────────┘
```

Dependency direction is strictly inward: `cli → domain`, and only
`integrations`/`infrastructure` may touch external systems. Domain code never
imports Typer, Rich, `bittensor`, `httpx`, or filesystem/process modules.

## Layering rules

| Layer | May import | Must not import |
| --- | --- | --- |
| `cli` | domain, stdlib, Typer, Rich | integrations/infrastructure directly from command bodies where a domain function can be used; `bittensor` |
| `domain` | stdlib only | CLI, integrations, infrastructure, third-party packages |
| `integrations` | domain, stdlib, approved external SDKs | CLI |
| `infrastructure` | domain, stdlib, approved I/O libraries | CLI |

`integrations` remains a reserved boundary (no SDK dependency is needed by the
current capabilities). `infrastructure` now contains the filesystem scanner;
all filesystem and catalog I/O lives there, never in `domain`.

## Package layout

```
src/subnetready/
├── __init__.py              # public __version__
├── __main__.py              # python -m subnetready
├── cli/
│   ├── app.py               # Typer app, version callback, command registration
│   └── commands/            # scan, doctor, btauth commands (presentation only)
├── domain/
│   ├── models.py            # Finding, ScanResult, Severity (immutable)
│   ├── rules.py             # pure rule engine over the JSON catalog
│   ├── auth.py              # pure btauth/1 payload builder + shape check
│   ├── version.py           # version resolution
│   └── capabilities.py      # capability status catalog (data only)
├── data/
│   ├── rules.json           # shared v10→v11 rule catalog
│   └── auth-spec.json       # btauth/1 spec + official golden vectors
├── integrations/__init__.py # reserved boundary for Bittensor/HTTP
└── infrastructure/
    └── scan.py              # filesystem walking + catalog loading (I/O)
web/                         # static Vite + TypeScript playground
```

`py.typed` is included so type information ships to consumers. Tests live in a
top-level `tests/` package. All configuration lives in `pyproject.toml`; there
is no `setup.py`, `setup.cfg`, `tox.ini`, or duplicated tool config.

## Runtime and build

- Python `>=3.10,<3.15` (the verified Bittensor v11 support window).
- Local development pinned to Python 3.12 via `.python-version`.
- `uv` manages environments and `uv.lock`; `uv_build` builds sdist and wheel.
- Runtime deps: Typer, Rich. Dev deps: pytest, Ruff, mypy, type stubs.
- `bittensor` is **not** a runtime dependency (ADR-0006). The btauth inspector
  reimplements only the documented byte-level payload format, not signatures.

## Verification architecture

One command, `make check`, runs: format check → lint → typecheck → tests →
build. The GitHub Actions workflow runs the same command on Python 3.10 and
3.12. Local and CI commands are intentionally identical so there is no
"works on my machine" gap.

## Extending the foundation

The golden rule: **CLI functions call domain/application functions; domain
never imports the CLI, the SDK, or any I/O library.** Filesystem, subprocess,
Bittensor, and HTTP access belong only in `integrations/` or `infrastructure/`.
The web playground consumes the same JSON catalogs but deliberately keeps a
small client-side evaluator; rule text has one source of truth (`data/`).

When a real capability is added:

1. Declare or update it in `domain/capabilities.py` first, marking it
   implemented only when real behavior exists.
2. Define the capability's pure data/functions in `domain` first.
3. Add external I/O (Bittensor client, HTTP, filesystem, subprocess) only in
   `integrations` or `infrastructure`.
4. Add a thin CLI command in `cli` that calls domain/application functions;
   keep argument parsing and output in the CLI, not the domain.
5. Add behavior-focused tests; never mock a real Bittensor integration and
   claim it works. Use isolated test identities and `test`/localnet endpoints.
6. Update this document, affected ADRs, `CLAUDE.md`, `README.md`, and
   `docs/bittensor-references.md` if SDK facts change, in the same commit.

The `project-context-maintenance` skill records this synchronization workflow
for AI agents. See `docs/development.md` for the day-to-day extension steps and
`docs/verification.md` for the command you must pass before committing.

## Decisions

Architecture decisions are recorded in `docs/decisions/`. Start with ADR-0001
for the index and the context in which these decisions were made.
