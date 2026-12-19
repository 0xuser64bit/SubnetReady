# SubnetReady

Developer infrastructure toolkit for the Bittensor SDK v11.

**Repository:** https://github.com/0xuser64bit/subnetready · **Live demo:** https://subnetready.vercel.app

SubnetReady finds v10-era assumptions in a subnet project, explains the exact
v11 replacement with official-documentation links, and inspects `btauth/1`
signed-request payloads. It is local-first, has no chain/network dependency,
and is safe for AI agents and CI.

> **Hackathon build (2026 Bittensor Global Hackathon — Developer Tools track).**
> Implemented: the SDK compatibility doctor and the btauth/1 payload inspector,
> available as a Python CLI and a static web playground. The subnet starter,
> localnet integration, and reusable CI checks remain planned.

## Why

Bittensor v11 is a structural rewrite: `AsyncSubtensor`, `Axon`, `Dendrite`,
`Synapse`, `bt.config`, and `bt.logging` are gone; reads moved to typed
namespaces and mutations became intents. A pinned `bittensor<11` fails silently.
SubnetReady catches these traps before they cost a deploy cycle.

## Quickstart

Requires Python 3.10–3.14 and `uv` (https://docs.astral.sh/uv/).

```bash
uv sync --all-groups
uv run subnetready --help
uv run subnetready doctor
uv run subnetready scan /path/to/your/subnet
uv run subnetready scan /path/to/your/subnet --json
uv run subnetready btauth golden --scheme ed25519
uv run python -m subnetready --version
```

Example findings output:

```
Bittensor v11 migration findings
┌──────────┬──────────────────┬──────────────────────┬──────────────────────────┐
│ HIGH     │ miner.py:12      │ AsyncSubtensor gone  │ async with bt.Subtensor…  │
│ MEDIUM   │ config.py:4      │ Renamed env var      │ Use BT_NETWORK             │
└──────────┴──────────────────┴──────────────────────┴──────────────────────────┘
```

`--json` emits a stable schema (`findings`, `files_scanned`, `files_skipped`,
`counts`) for agents and CI.

## Commands

| Command | Purpose |
| --- | --- |
| `subnetready scan [PATH] [--json]` | Static scan for v10→v11 migration issues. |
| `subnetready diagnose [PATH] [--json]` | Compatibility alias for `scan`. |
| `subnetready doctor [--json]` | Active rule catalog and SDK target (11.3.15). |
| `subnetready btauth payload --sender SS58 [options]` | Build/check a `btauth/1` payload. |
| `subnetready btauth golden [--scheme ...]` | Print the official golden vector. |

## btauth/1 inspector — scope

The inspector builds the canonical eight-line payload, hashes raw body bytes,
checks request shape, and verifies the published golden vector. It does **not**
verify signatures: real verification requires `bt.http_auth.verify` with trusted
sender keys. No keys, wallets, secrets, or network calls are involved.

## Web playground

**Live:** https://subnetready.vercel.app

A static, client-side playground lives in `web/`. It uses the same checked
catalogs (`rules.json`, `auth-spec.json`) as the CLI and deploys to Vercel with
no backend or database. Everything runs in the browser tab and no code or
payload you enter leaves the device.

- **Migration scanner** — line-numbered editor with live scanning, four example
  snippets, local file open and drag-and-drop (200 KB cap), severity tally,
  findings with the exact v11 fix and official docs link, and Copy JSON.
- **btauth/1 inspector** — official ed25519/sr25519 golden vectors, every
  catalog scheme, shape checks with field-level issues, raw-body SHA-256 and
  UTF-8 byte count, and Copy payload (8 lines, no trailing newline).
- **Rulebook** — all 13 rules filterable by severity, each with its catalog id,
  tags, and primary source link.
- **CLI section** — copyable setup and scan commands plus a real `--json`
  excerpt.

The editorial "field manual" design self-hosts Instrument Serif, Instrument
Sans, and IBM Plex Mono (SIL OFL; license texts in `web/public/fonts/`) and
makes zero third-party network requests at runtime.

```bash
cd web && npm install && npm run build && npm run preview
```

## Verification

```bash
make check                 # format + lint + typecheck + tests + build
cd web && npm run build    # static web build
```

CI runs `make check` on Python 3.10 and 3.12. See `docs/verification.md`.

## Documentation map

- `docs/product-brief.md` — scope, capabilities, non-goals.
- `docs/architecture.md` — layers and extension rules.
- `docs/decisions/` — architecture decision records.
- `docs/bittensor-references.md` — verified v11 facts and URLs.
- `docs/security-and-testing-principles.md` — security and testing rules.
- `docs/development.md` — local setup and dependency changes.
- `docs/verification.md` — exact local/CI commands.
- `docs/superpowers/specs/` — product design spec and plan.
- `CHANGELOG.md` — notable changes.
- `CLAUDE.md` — compressed context for coding agents.

## Constraints

Open-source, local-first, $0 additional infrastructure or API spend, minimal
dependencies, and actual v11 compatibility. No mainnet transactions, wallet
secrets, paid APIs, databases, or backend services.
