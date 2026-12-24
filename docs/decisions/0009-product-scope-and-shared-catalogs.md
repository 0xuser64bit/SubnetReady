# ADR-0009: Hackathon product scope and shared catalogs

**Status:** Accepted (2026-12-19); scope extended by ADR-0010 to ADR-0013
**Context:** The engineering foundation was complete but had no product. The
2026 Bittensor Global Hackathon requires a working, demoable, open-source
prototype. The repo's planned capabilities include a compatibility doctor and
btauth conformance work.

## Decision

1. Implement the **SDK compatibility doctor** and a **btauth/1 payload
   inspector** as the hackathon product (Developer Tools track). Leave the
   subnet starter, localnet integration, and reusable CI checks as planned data
   in `domain/capabilities.py`.
2. Ship a static web playground that consumes the same checked JSON catalogs as
   the CLI. Rule and btauth text has one source of truth: `src/subnetready/data`.
3. Keep `bittensor` out of runtime dependencies. The btauth tool reimplements
   only the documented byte payload format; it does not verify signatures and
   never claims to replace `bt.http_auth.verify`.
4. Keep the web app backend-free and deploy it as static files on Vercel. No
   database, secrets, paid APIs, or hosted services.

## Consequences

- Positive: offline, deterministic, fully testable; safe for agents and CI;
  fast to demo; no chain funds or keys; minimal cost.
- Negative: the web evaluator is a small intentional duplication of control
  flow (not rule text); changes to rule semantics must keep CLI and web tests
  aligned.
- Future signature verification should live in `integrations/` using a real SDK
  client and isolated test identities, never by extending the payload inspector
  with cryptography.

## Alternatives rejected

- CLI-only: weak demo for judges and video.
- Full-stack with backend/database: violates $0/local-first constraints and
  adds secrets/infrastructure for no product benefit.
- Reimplementing sr25519/ed25519 verification: high risk and false confidence;
  the SDK already provides it.
