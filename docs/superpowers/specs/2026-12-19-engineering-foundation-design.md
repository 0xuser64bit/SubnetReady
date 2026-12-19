# SubnetReady Engineering Foundation — Design

**Date:** 2026-12-19
**Status:** Approved by project owner for execution in this session.
**Scope:** Foundation only. No product features.

## Intent

SubnetReady is a Python-first, CLI-oriented developer infrastructure toolkit for
the Bittensor SDK v11. This document records the approved shape of the
*foundation*: a reproducible, installable package with a minimal CLI, a
meaningful test suite, aligned local/CI verification, documented architecture,
and Claude Code context that survives across sessions. The eventual product
(compatibility doctor, migration engine, HTTP auth conformance, localnet
integration, GitHub Actions checks) is explicitly out of scope here.

The repository was empty at the start (no Git history, no files, system Python
3.9.6, no `uv`). Everything is greenfield. The foundation must therefore make
the decisions that a fresh engineer or an AI agent would otherwise rediscover.

## Goals

- A fresh developer can clone, install, run the CLI, run tests, run quality
  checks, and build a distributable package using one documented command set.
- The same command set runs unchanged in GitHub Actions.
- A new Claude Code session can understand the project from `CLAUDE.md` and
  `docs/` alone.
- Bittensor facts are recorded from primary sources with verified versions;
  no legacy v10 assumptions are encoded.
- Dependencies are minimal; no paid/hosted infrastructure is introduced.

## Non-goals / anti-goals

- No compatibility doctor, migration engine, auth engine, subnet starter, or
  localnet integration implementation.
- No Axon/Dendrite/Synapse assumptions (removed in v11).
- No `bittensor` runtime dependency in the foundation's package metadata: the
  foundation's CLI must run in a clean environment without needing the heavy
  SDK. The SDK will be added as a dependency only when a feature needs it.
- No MCP servers, databases, frontends, hosted services, or multi-agent
  orchestration.
- No installation of the Superpowers framework or unrelated tooling.

## Constraints (from the owner)

- Solo founder; Claude Pro subscription; $0 additional infrastructure or API
  spend; open-source and local-first.
- Python-first, CLI-oriented; minimal dependencies; no premature abstraction.
- Actual Bittensor v11 compatibility, never outdated v10 assumptions.
- Small, meaningful, conventional commits; no push/publish.

## Approaches considered

### Environment and packaging
1. **pip + venv + setuptools** — universally available, but slower and without
   a lockfile by default; conflicts with the "reproducible environments" goal.
2. **Poetry** — capable, but adds a tool and dependency group model that `uv`
   supersedes for this use case.
3. **`uv` + `uv_build` + `src/` layout** — chosen. Official Astral recommendation
   (uv 0.14.0, `uv_build>=0.14,<0.15`), single `pyproject.toml`, `uv.lock`
   committed, fast reproducible environments, zero-config build backend. `uv`
   is free and open-source. It is not a paid service.

### CLI
Typer + Rich are already dependencies of `bittensor` 11.x itself, are the
official SDK's own CLI choices, and give a clean `subnetready --help` /
`--version` with minimal code. Chosen. The heavy SDK itself is *not* a
foundation dependency (see anti-goals).

### Quality
Ruff (lint + format), pytest, mypy (strict-ish), all configured in
`pyproject.toml` and invoked through `uv run`. Chosen over black+isort+flake8
(four tools) and over pyright (would add a Node.js toolchain).

### Architecture
Four thin layers, no empty scaffolding:
- `subnetready.cli` — Typer app and command functions (presentation).
- `subnetready.domain` — pure, dependency-free logic (version, capability
  metadata). No I/O, no SDK imports.
- `subnetready.integrations` — reserved for Bittensor/HTTP adapters; contains
  only a documented boundary marker in the foundation.
- `subnetready.infrastructure` — reserved for subprocess/filesystem/GitHub
  Actions adapters; documented boundary only.

`__main__.py` provides `python -m subnetready` parity. A single `__init__.py`
exports `__version__` from `importlib.metadata` with a safe fallback for an
uninstalled source tree.

## Verified technical references (primary sources)

| Topic | Source | Verified fact |
| --- | --- | --- |
| v11 migration | https://www.bittensor.com/docs/migration | v11 replaces `bittensor` 10.x + `bittensor-cli` 9.x + `bittensor_wallet` with one `bittensor` 11.x package; CLI (`btcli`) included; wallets keyfile-compatible. |
| Python support | https://pypi.org/project/bittensor/ | `bittensor` 11.3.15 requires `>=3.10,<3.15`; wheels for Linux/macOS; Windows via WSL. |
| SDK primitives | https://www.bittensor.com/docs/sdk | `bt.Subtensor` (blocking/async), `bt.Wallet`, unit-tagged `Balance`, intent dataclasses + `plan`/`execute`, `ExtrinsicResult`, `Policy`. |
| Signed requests | https://www.bittensor.com/docs/guides/signed-requests | `bt.http_auth.sign` / `verify` (btauth/1); no Axon/Dendrite; hash raw bytes; pin trusted sender crypto scheme. |
| uv projects | https://docs.astral.sh/uv/concepts/projects/init/ | `uv init --lib` uses `src/<pkg>/`, `py.typed`, and a build backend; `uv.lock` committed. |
| uv build backend | https://docs.astral.sh/uv/concepts/build-backend/ | `uv_build>=0.14,<0.15`, backend `uv_build`; pure-Python only. |
| Packaging guide | https://packaging.python.org/en/latest/guides/writing-pyproject-toml/ | `[project]`, `[dependency-groups]`, `[tool.*]` tables in one `pyproject.toml`. |
| Claude Code skills | https://code.claude.com/docs/en/skills | `SKILL.md` with YAML frontmatter (`name`, `description`); progressive disclosure; `context: fork` option. |
| Claude Code rules/agents | https://code.claude.com/docs/en/claude-directory | `.claude/rules/`, `.claude/skills/`, `.claude/agents/`; rules with `paths:` load contextually. |
| Claude Code hooks | https://code.claude.com/docs/en/hooks-guide | Hooks are deterministic shell commands; prefer command hooks; use only for real automation. |

The foundation pins Python `>=3.10,<3.15` (the v11 support window) and tests
against 3.10 and 3.12 (the locally available interpreters). `bittensor` is
recorded as `>=11,<12` in documentation but not installed in the foundation
environment; when a feature needs it, it will be added with an upper bound and
the lockfile updated deliberately.

## Decisions locked for this foundation

- Package name `subnetready`; import name `subnetready`; version `0.1.0`.
- CLI command `subnetready` with `--version` and `--help`; group `diagnose`
  reserved but implemented only as a documented placeholder that exits with a
  helpful "not yet implemented" message (no fake product behavior).
- No Docker, no GitHub Actions service containers, no localnet scripts in the
  foundation. ADR-0007 records when Docker becomes justified.
- One deterministic Claude Code hook: `PostToolUse` on `Edit|Write|MultiEdit`
  runs `ruff format` on changed Python files only (if Ruff is available in the
  environment); no build, test, or network hooks. CI remains the verification
  gate. The hook must be silent when Ruff is unavailable.
- `.claude/agents/` remains empty in the foundation (no genuinely independent
  specialist yet); a `README.md` explains the convention without creating an
  artificial reviewer.

## What is left to the implementer

Execute the linked implementation plan task by task, with one conventional
commit per task, verifying each task before committing. The plan is the source
of truth for exact files, signatures, tests, and commands.

**Implementation plan:** `docs/superpowers/plans/2026-12-19-engineering-foundation.md`
