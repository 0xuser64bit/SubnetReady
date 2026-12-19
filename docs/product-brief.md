# SubnetReady — Product Brief

## Identity

SubnetReady is a developer infrastructure toolkit for the Bittensor SDK v11.
It is Python-first, CLI-oriented, open-source, and local-first. It is built
for solo developers shipping subnets and for AI coding agents that need a
stable, verifiable foundation to work against.

## Hackathon positioning

2026 Bittensor Global Hackathon — **Developer Tools & Infrastructure** track.
The shipped prototype is the v11 Migration Workbench: a static migration
scanner, a machine-readable doctor report, a btauth/1 payload inspector, and a
static web playground. All share checked JSON catalogs and cite primary docs.

## Implemented capabilities

1. **SDK compatibility and migration diagnostics** — `subnetready scan` detects
   v10-era SDK assumptions and gives documented v11 fixes with source URLs.
2. **btauth/1 payload inspection** — `subnetready btauth` builds the canonical
   signed-request payload and validates shape and the official golden vectors.

## Planned capabilities (not implemented)

1. **v11-compatible subnet starter** — scaffold a subnet project correct for
   v11 from day one.
2. **Localnet integration testing** — verify a subnet against a local node.
3. **GitHub Actions readiness checks** — reusable CI checks for v11 readiness.

## Product surfaces

- Python library with a pure domain layer and thin CLI/infrastructure adapters.
- `subnetready` CLI (Typer + Rich) with stable JSON output for agents and CI.
- Static web playground (`web/`) built with Vite + TypeScript and deployed to
  Vercel as static files; no backend, database, or secrets.

## Non-goals / anti-goals

- No paid APIs, hosted infrastructure, databases, or backend services.
- No wallet secrets, seed phrases, private keys, or mainnet transactions.
- No outdated v10 assumptions presented as current API.
- No mocks that claim a real Bittensor integration works. The btauth tool is a
  payload inspector, not a signature verifier.
- No AI runtime dependency; coding agents are a development tool, not runtime.
