# ADR-0013: Ship an MCP server and an Action without new dependencies

**Status:** Accepted (2026-12-24)

## Context

Coding agents write much of the new v11 code, and teams want the check on pull requests.

## Decision

- Implement the MCP stdio server directly: it needs a handful of JSON-RPC methods, and
  the official library would add many dependencies to a checker that has three. Verify
  it with the official client.
- Publish a composite action that runs this repository at the version the workflow
  names. Pass inputs through environment variables, never into shell source.

## Consequences

The tools are read-only and confined to the directory the server starts in. Protocol
changes must be followed by hand.
