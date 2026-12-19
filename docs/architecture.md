# Architecture Overview

## Purpose

This document is the map a new engineer or AI agent reads first. It describes
the *foundation's* architecture. Product capabilities are intentionally absent.

## System shape

SubnetReady is a Python library plus a CLI. There is no server, no database,
and no background service. The CLI is the primary user interface; every
capability is also reachable as a Python function so it can be tested and
reused from scripts or GitHub Actions.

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

In the foundation, `integrations` and `infrastructure` contain only a docstring
that records their boundary. They are not empty placeholders for hypothetical
features; they mark where future external I/O must live.

## Package layout

```
src/subnetready/
├── __init__.py              # public __version__
├── __main__.py              # python -m subnetready
├── cli/
│   ├── __init__.py
│   └── app.py               # Typer app, version callback, diagnose placeholder
├── domain/
│   ├── __init__.py
│   ├── version.py           # version resolution
│   └── capabilities.py      # planned capability catalog (data only)
├── integrations/__init__.py # reserved boundary for Bittensor/HTTP
└── infrastructure/__init__.py # reserved boundary for FS/subprocess/CI
```

`py.typed` is included so type information ships to consumers. Tests live in a
top-level `tests/` package. All configuration lives in `pyproject.toml`; there
is no `setup.py`, `setup.cfg`, `tox.ini`, or duplicated tool config.

## Runtime and build

- Python `>=3.10,<3.15` (the verified Bittensor v11 support window).
- Local development pinned to Python 3.12 via `.python-version`.
- `uv` manages environments and `uv.lock`; `uv_build` builds sdist and wheel.
- Runtime deps: Typer, Rich. Dev deps: pytest, Ruff, mypy, type stubs.
- `bittensor` is **not** a foundation runtime dependency (ADR-0006).

## Verification architecture

One command, `make check`, runs: format check → lint → typecheck → tests →
build. The GitHub Actions workflow runs the same command on Python 3.10 and
3.12. Local and CI commands are intentionally identical so there is no
"works on my machine" gap.

## Extending the foundation

When a real capability is added:

1. Define the capability's pure data/functions in `domain` first.
2. Add external I/O (Bittensor client, HTTP, filesystem, subprocess) only in
   `integrations` or `infrastructure`.
3. Add a thin CLI command in `cli` that calls domain/application functions.
4. Add behavior-focused tests; never mock a real Bittensor integration and
   claim it works.
5. Update `domain/capabilities.py`, this document, affected ADRs, `CLAUDE.md`,
   and `docs/bittensor-references.md` if SDK facts change.

The `project-context-maintenance` skill records this synchronization workflow
for AI agents.

## Decisions

Architecture decisions are recorded in `docs/decisions/`. Start with ADR-0001
for the index and the context in which these decisions were made.
