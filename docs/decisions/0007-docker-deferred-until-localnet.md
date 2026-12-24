# ADR-0007: Defer Docker until localnet integration is real

- Status: Superseded by ADR-0011
- Date: 2026-12-19

## Context

Bittensor localnet integration testing may eventually need a local chain node.
Docker could provide that node, but adding Docker files, service containers, or
compose configuration to the foundation would introduce infrastructure with no
consuming feature. The owner requires Docker only where local Bittensor
integration genuinely requires it.

## Decision

Do not add Dockerfiles, compose files, CI service containers, or wrapper
scripts in the foundation. When a real localnet test exists, add the minimum
Docker setup needed for that test, document why a local node is required, and
supersede this ADR.

## Consequences

- No unused infrastructure in the foundation.
- CI stays fast and dependency-light.
- The future localnet work has a clear, documented decision point.
