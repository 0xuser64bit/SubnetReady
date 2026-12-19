# SubnetReady v11 Migration Workbench — Design

**Date:** 2026-12-19
**Status:** Approved by project owner for execution (standing directive: decide autonomously, no approval round-trips).
**Event:** 2026 Bittensor Global Hackathon — Developer Tools & Infrastructure track.

## Intent

The foundation repository is complete and green but has no product. The
hackathon requires a working prototype, an open-source repository, setup docs,
and a demo. SubnetReady already has the correct identity: a Python-first,
CLI-oriented toolkit for Bittensor SDK v11. This design turns that foundation
into a usable product without inventing chain calls, using secrets, or needing
mainnet access.

**Product.** SubnetReady v11 Migration Workbench: a local-first toolkit that
finds v10-era assumptions in a codebase, explains the exact v11 replacement
with official-documentation links, and lets developers inspect/verify
`btauth/1` signed-request payloads. It ships as a Python CLI and a static web
playground driven by the same checked JSON catalogs.

## Why this product

- It is one of the foundation's planned capabilities (SDK compatibility
  doctor), so it is native to the repo rather than bolted on.
- It is honest and offline: analysis is static; btauth verification is a pure
  payload/pattern concern. No mocked SDK calls, no chain connection, no funds.
- It is verifiable: behavior is covered by deterministic tests, including the
  official `btauth/1` golden test vector.
- It is demoable: a web playground on Vercel plus a CLI in the same release.

## Users

- A solo subnet developer migrating a v10 project to v11.
- An AI coding agent that needs machine-readable, cited rules it can apply.
- A reviewer who wants to see findings and fixes in a browser without setup.

## Goals

1. A `subnetready scan <path>` CLI that produces deterministic, severity-ranked
   findings with file/line, v11 replacement, and source URL.
2. A pure Python rules engine (`domain/`) with strict typing and no I/O, so the
   same logic is testable and reusable.
3. A `subnetready doctor --json` output that agents can consume.
4. A browser playground: paste code to scan it, switch to a btauth tab that
   builds the eight-line payload and verifies a canonical shape, with a
   visible golden-vector fixture.
5. One shared `rules.json` catalog and one `auth-spec.json` catalog consumed by
   both CLI and web app; no duplicated rule text.
6. Complete docs/context synchronization, CI green, GitHub push, Vercel deploy.

## Non-goals / anti-goals

- No wallet secrets, seed phrases, private keys, mainnet transactions, or
  network calls in product code or tests.
- No claim that the CLI connects to a chain or that it verifies real signatures
  with the SDK. The btauth tool is a *payload inspector*: it builds payloads and
  checks canonical header/body shape against the official golden vector. Real
  cryptographic verification belongs to `bt.http_auth.verify` in a real server.
- No Axon/Dendrite/Synapse assumptions encoded as current API.
- No paid services or databases. Vercel static hosting is free and the web app
  has no backend.
- No fake integrations, no "AI runtime" dependency.

## Constraints (from the owner and repo)

- Python `>=3.10,<3.15`, local 3.12, `uv` + `uv.lock`, `make check` is the gate.
- Runtime dependencies stay minimal; the SDK is not a foundation dependency.
- Conventional commits, one coherent unit per commit, verified before commit.
- `domain/` stays pure (stdlib only); external I/O only in infrastructure.
- `make check` must remain green locally and in CI (3.10 and 3.12).

## Approaches considered

### CLI + web architecture

1. **CLI only** — fastest, but hackathon judges and demo video benefit from a
   visual artifact. Rejected as insufficient for "production-grade platform".
2. **Full-stack with backend/database** — unnecessary, adds cost, secrets, and
   deployment complexity. Rejected against $0 infrastructure and local-first.
3. **CLI plus static web app sharing JSON catalogs** — chosen. One source of
   truth for rules; the web app is a client-side evaluator of the same data;
   deployable to Vercel as static output; fully offline and deterministic.

### Rule engine

1. **Regex-only script in the CLI** — quick but untestable and hard to share.
   Rejected.
2. **Pure dataclass rule engine with explicit finding types** — chosen. Rules
   are data (`Rule` dataclasses), matching is pure, testable, and serializable.

### btauth tool

1. **Import `bittensor` and call `bt.http_auth.verify`** — would require the
   heavy SDK, wallets, and careful key handling; impossible offline without
   secrets. Rejected for a local-first foundation.
2. **Reimplement sr25519 verification** — high risk, fake-confidence, and
   duplicates the SDK. Rejected.
3. **Pure payload inspector + golden-vector validation** — chosen. Builds the
   exact eight-line payload from method/path/body/nonce/sender/receiver, hashes
   raw bytes with `hashlib.sha256`, validates header shape and the official
   golden vector, and clearly states that signature verification belongs to
   `bt.http_auth.verify`. Honest and fully testable.

## Product shape

```
src/subnetready/
  domain/
    models.py        # Finding, Severity, ScanResult, AuthPayload (immutable)
    rules.py         # Rule catalog + pure scan_text/scan_file_content
    auth.py          # btauth/1 payload builder + shape checker (pure)
  infrastructure/
    scan.py          # filesystem walking, path filtering, JSON catalog load
  cli/
    commands/scan.py # scan command (Rich output)
    commands/doctor.py # doctor command (Machine JSON / Rich)
    commands/btauth.py # btauth payload command
  data/
    rules.json       # shared v10→v11 rule catalog (CLI + web)
    auth-spec.json   # btauth/1 header names, scheme, golden vector
web/
  index.html
  package.json       # Vite + vanilla TS; static build to dist
  tsconfig.json
  src/
    main.ts          # tabs, code input, findings renderer, payload builder
    styles.css       # distinctive visual system
    types.ts
  public/            # copied catalogs at build time (script)
  vercel.json        # static deployment config
```

## Rule catalog (initial, source-backed)

Each rule has: `id`, `title`, `severity`, `pattern` (Python regex), `message`,
`replacement`, `source` URL, and `tags`. Rules cover the primary migration
traps verified from `bittensor.com/docs/migration`:

- `bittensor-cli` / `bittensor_wallet` imports and pinned `<11`.
- `AsyncSubtensor`, `bt.initialize()`, `bt.Axon`, `bt.Dendrite`, `bt.Synapse`,
  `bt.config`, `bt.logging`, `weight_utils`, legacy env vars,
  `query_subtensor`, `get_balance`-style reads, `.tao` on alpha.
- Intents/plan/execute, typed `Balance`, `ExtrinsicResult.error.code`.

Only rules that map to verified facts are included; each cites its source.

## btauth inspector behavior

- Input: method, percent-encoded request target, raw body bytes (as UTF-8 in
  the web app), nonce (string, treated as decimal), sender SS58, optional
  receiver SS58, scheme (`sr25519`/`ed25519`).
- Output: canonical 8-line payload, SHA-256 hex of raw body, header shape
  checklist, and golden-vector verification result.
- Enforces: no trailing newline, lowercase hex, uppercase method, receiver `-`
  when unbound, nonce as string (never parsed to JS number).
- Never accepts or logs a signature/private key.

## Verification plan

- `make check` (format, lint, mypy strict, pytest, build) green after each commit.
- Tests: rule matching (positive/negative), severity ordering, JSON shape,
  CLI exit codes and output, import boundary, docs links, golden vector payload
  and body hash, shape check failures (wrong receiver, bad nonce, lowercase hex).
- Web: `npm run build` produces static output; `vercel` deploy health check.
- Docs: `CLAUDE.md`, `README.md`, `docs/architecture.md`, `product-brief.md`,
  `capabilities.py`, `bittensor-references.md`, ADRs updated in one commit.

## Remaining to the implementer

Execute commit-by-commit: (1) design docs, (2) domain models + rules + tests,
(3) CLI commands + tests, (4) btauth domain + tests, (5) filesystem + catalog
loading + tests, (6) context/docs sync, (7) web playground, (8) GitHub push and
Vercel deploy. Each commit keeps `make check` green.
