# SubnetReady

Developer infrastructure toolkit for the Bittensor SDK v11.

> **Status: engineering foundation only.** The compatibility doctor, migration
> engine, HTTP auth conformance tester, localnet integration, and subnet starter
> are *planned*, not implemented. See `docs/product-brief.md`.

## What is here

- Installable Python package with a clean `src/` layout.
- Minimal CLI (`subnetready`) with `--help`, `--version`, and a clearly labeled
  `diagnose` placeholder.
- Reproducible `uv` environment and committed `uv.lock`.
- Formatting, linting, type checking, tests, and build behind `make check`.
- GitHub Actions verification matching local commands.
- Architecture, ADRs, security/testing principles, verified Bittensor v11
  references, and Claude Code project context.

## Quickstart

Requires Python 3.10–3.14 and `uv` (https://docs.astral.sh/uv/).

```bash
uv sync --all-groups
uv run subnetready --help
uv run subnetready --version
uv run python -m subnetready --version
```

Run the full verification gate:

```bash
make check
```

## Documentation map

- `docs/product-brief.md` — scope, planned capabilities, non-goals.
- `docs/architecture.md` — layers, package layout, extension rules.
- `docs/decisions/` — architecture decision records.
- `docs/bittensor-references.md` — verified v11 facts from primary sources.
- `docs/security-and-testing-principles.md` — security and testing rules.
- `docs/development.md` — local development workflow.
- `docs/verification.md` — exact local/CI commands and troubleshooting.
- `CHANGELOG.md` — notable changes.
- `CLAUDE.md` — compressed context for Claude Code sessions.

## Constraints

Open-source, local-first, $0 additional infrastructure or API spend, minimal
dependencies, and actual Bittensor v11 compatibility. No mainnet transactions,
wallet secrets, paid APIs, databases, frontends, or AI runtime dependency.

See `CONTRIBUTING.md` before making changes.
