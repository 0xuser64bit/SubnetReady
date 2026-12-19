# ADR-0001: Record architecture decisions

- Status: Accepted
- Date: 2026-12-19

## Context

SubnetReady started as an empty repository. A solo founder and AI coding
agents will make many decisions over time. Without a record, the same choices
get relitigated and documentation drifts from code.

## Decision

Keep short Architecture Decision Records in `docs/decisions/`. Each ADR states
context, decision, and consequences. ADRs are immutable once accepted; amend
with a new ADR that supersedes the old one. `CLAUDE.md` and
`docs/architecture.md` link to them rather than duplicating them.

## Consequences

- Every non-trivial foundation choice has a durable explanation.
- AI agents can read the rationale without conversation history.
- Adding an ADR is required when a choice changes architecture, dependencies,
  supported versions, or the verification workflow.
