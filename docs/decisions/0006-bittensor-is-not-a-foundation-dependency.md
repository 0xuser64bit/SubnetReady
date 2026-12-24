# ADR-0006: Do not depend on Bittensor in the foundation

- Status: Accepted; ADR-0011 adds one optional exception
- Date: 2026-12-19

## Context

SubnetReady is *about* Bittensor v11, so it is tempting to add `bittensor` to
`[project.dependencies]` immediately. But the foundation's CLI only prints
help and version. Adding the SDK now would make a clean install download and
build a large dependency, slow every CI job, and create the illusion that a
real chain integration exists. The SDK also depends on a Rust core and native
wheels that are unnecessary for foundation verification.

## Decision

The foundation's package metadata depends only on Typer and Rich. Bittensor
facts are documented from primary sources in `docs/bittensor-references.md`
and encoded as planning data in `domain/capabilities.py`. The SDK will be added
as a dependency only when the first real integration feature lands, with an
explicit upper bound and a deliberate lockfile update.

## Consequences

- `uv sync` is fast and works on every supported platform.
- Importing `subnetready` cannot accidentally require chain connectivity.
- No test can falsely imply a working Bittensor integration.
- When the SDK is added, update this ADR and the capability catalog first.
