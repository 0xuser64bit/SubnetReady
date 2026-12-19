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
  https://subnetready.vercel.app — see README. Editorial field-manual design
  with self-hosted fonts (SIL OFL, zero third-party requests): migration
  scanner with line-numbered editor, local file open/drag-drop and Copy JSON;
  btauth/1 inspector across all schemes with golden-vector matching and
  field-level shape issues; severity-filterable rulebook; CLI quickstart; Open
  Graph card.

### Changed

- Capability catalog now marks the doctor and btauth inspector implemented.
- README, product brief, architecture, verification, security principles, and
  agent context refreshed for the hackathon product.
- Web playground rebuilt from scratch as a warm paper editorial interface
  (Instrument Serif/Sans, IBM Plex Mono) with real interactions, responsive
  layouts down to 390 px, keyboard tabs, and live regions.

### Fixed

- `pinned-v10` now catches every dependency pin below v11 (`bittensor<11`,
  `bittensor==10.2.0`, `bittensor~=10.1`) instead of only `bittensor<10`;
  `bittensor>=11,<12` and `bittensor==11.3.15` stay clean. Covered by tests.
- Scanning a single file path now reports the file name as each finding's
  `source` instead of `.`; covered by a test.

## 0.1.0

- Foundation established: installable package, minimal CLI, reproducible `uv`
  environment, aligned local/CI verification, architecture docs, ADRs, and
  verified Bittensor v11 references.
