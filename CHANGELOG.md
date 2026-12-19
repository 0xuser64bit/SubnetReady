# Changelog

## Unreleased

### Added

- `subnetready scan` / `diagnose`: deterministic v10→v11 migration scanner with
  severity-ranked findings, remediation, and official source links.
- `subnetready doctor [--json]`: machine-readable rule catalog and SDK target.
- `subnetready btauth payload|golden`: btauth/1 payload builder, raw-body SHA-256,
  shape checks, and official golden-vector verification.
- Checked catalogs in `src/subnetready/data/` shared with the web playground.
- Product design spec and implementation plan under `docs/superpowers/`.
- Static web playground under `web/` (Vite + TypeScript), deployed at
  https://subnetready.vercel.app — see README.

### Changed

- Capability catalog now marks the doctor and btauth inspector implemented.
- README, product brief, architecture, verification, security principles, and
  agent context refreshed for the hackathon product.

## 0.1.0

- Foundation established: installable package, minimal CLI, reproducible `uv`
  environment, aligned local/CI verification, architecture docs, ADRs, and
  verified Bittensor v11 references.
