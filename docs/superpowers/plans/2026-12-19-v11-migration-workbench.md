# SubnetReady v11 Migration Workbench — Implementation Plan

> For agentic workers: implement sequentially, one conventional commit per task,
> verify with `make check` before each commit. Keep the repository green.

**Goal:** Ship a production-grade Developer Tools product: a v10→v11 migration
scanner and btauth/1 payload inspector available as CLI and static web app.

**Spec:** `docs/superpowers/specs/2026-12-19-v11-migration-workbench-design.md`

## Global constraints

- `make check` green after every commit; `domain/` pure stdlib; strict mypy.
- No `bittensor` runtime dependency, no secrets, no mainnet, no network in tests.
- No fake cryptographic verification; btauth tool is an inspector only.
- Docs/context synchronized in the same commit as behavior changes.

## Task 1 — Product design documents (docs only)

- Create spec and this plan. Commit: `docs: design v11 migration workbench`.

## Task 2 — Pure domain models + rule engine + catalog

Files: `src/subnetready/domain/models.py`, `rules.py`, `src/subnetready/data/rules.json`, tests.
Interfaces:
- `Severity` enum; `Finding` frozen dataclass; `ScanResult` frozen dataclass.
- `Rule` frozen dataclass with regex compiled at module load.
- `load_rules() -> tuple[Rule, ...]` reads the JSON catalog from package data.
- `scan_content(text: str, *, source: str) -> tuple[Finding, ...]` pure; matches
  each rule's regex per line, returns findings with line/column, sorted by
  severity then source order then line.
- Tests: positive/negative matches, severity ordering, no-match empty result,
  catalog integrity (unique ids, valid regex, source URLs are https).
Verify: `make check`. Commit: `feat(domain): v10-to-v11 migration rule engine`.

## Task 3 — btauth/1 payload inspector (pure domain)

Files: `src/subnetready/domain/auth.py`, `src/subnetready/data/auth-spec.json`, tests.
Interfaces:
- `AuthInput` frozen dataclass (method, target, body bytes, nonce str, sender,
  receiver optional, scheme).
- `build_payload(input: AuthInput) -> bytes` — exact 8 lines, no trailing newline.
- `body_hash(body: bytes) -> str` — lowercase SHA-256 hex.
- `AuthShape` result with checklist of field validity; `check_shape(input) -> AuthShape`.
- Golden vector constants from official docs (Alice/Bob sr25519 and ed25519
  addresses, nonce, body, target, hash, ed25519 signature).
- Tests: golden payload exact bytes, golden hash, uppercase method, `-` receiver,
  no trailing newline, reject lowercase/parsed nonce schemes, reject unknown scheme.
Verify: `make check`. Commit: `feat(domain): btauth/1 payload inspector with golden vectors`.

## Task 4 — Filesystem scanner + shared catalog loader (infrastructure)

Files: `src/subnetready/infrastructure/scan.py`, tests.
Interfaces:
- `scan_path(root: Path, *, exclude: tuple[str, ...] = (...)) -> ScanResult`
  walks text files, skips binary/large/ignored dirs, uses `scan_content`.
- `load_catalog(name: str) -> dict` loads package JSON via `importlib.resources`.
- Tests: temp fixture tree finds expected findings, skips `.venv`/`.git`/binary,
  deterministic ordering, catalog loads.
Verify: `make check`. Commit: `feat(infrastructure): filesystem migration scanner`.

## Task 5 — CLI commands

Files: `cli/commands/scan.py`, `cli/commands/doctor.py`, `cli/commands/btauth.py`,
`cli/app.py` updates, tests.
Interfaces:
- `subnetready scan [PATH] [--json]` — Rich table or JSON findings.
- `subnetready doctor --json` — machine-readable rule catalog + readiness summary.
- `subnetready btauth payload [--method --target --body --nonce --sender --receiver --scheme]`.
- `subnetready btauth golden` — prints official golden vector payload/hash.
- Tests via `CliRunner`: success, JSON parse, placeholder replaced, exit codes.
Verify: `make check`. Commit: `feat(cli): migration scan, doctor, and btauth commands`.

## Task 6 — Project context and documentation sync

Update: README, CLAUDE.md, docs/product-brief.md, docs/architecture.md,
docs/verification.md, docs/bittensor-references.md, CHANGELOG.md,
domain/capabilities.py, new ADR-0009, `.claude/skills/bittensor-v11-engineering`
scope guard, docs/security-and-testing-principles.md.
Verify: `make check` (docs-link test). Commit: `docs: synchronize product context and capabilities`.

## Task 7 — Static web playground

Files: `web/*` (Vite + TypeScript, no framework), build script to copy catalogs,
`vercel.json`.
Interfaces:
- Two tabs: Migration Scanner (paste code → findings table) and btauth Payload
  (form → payload + hash + shape + golden vector).
- Loads `rules.json`/`auth-spec.json` from `public/catalog/`; client-side logic
  mirrors the pure domain rules (documented as a deliberate small bridge).
- Distinctive visual system, responsive, keyboard focus, reduced motion.
- `npm run build` green; `vercel build` or local preview smoke check.
Verify: `npm run build` + `make check`. Commit: `feat(web): v11 migration and btauth playground`.

## Task 8 — GitHub + Vercel

- `git remote add origin git@github.com:0xuser64bit/subnetready.git`; push `main`.
- `vercel link --yes` (or `vercel --prod` with project settings) and deploy.
- Verify live URL responds; record URL in README.
Commits/tags as needed; no co-author trailers.

## Self-review

- Every planned capability from the foundation is either implemented (doctor,
  btauth) or explicitly still planned (starter, localnet, CI checks).
- Golden vectors come from the official docs, not model memory.
- The web app is a client-side view of the same catalogs; no duplicated source
  of truth for rule text.
- All verification is reproducible offline except the final deploy.
