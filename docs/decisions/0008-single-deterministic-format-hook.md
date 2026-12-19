# ADR-0008: One deterministic formatting hook

- Status: Accepted
- Date: 2026-12-19

## Context

Claude Code hooks can automate deterministic actions. Formatting changed Python
files is a good fit: it is mechanical, fast, and improves consistency. Tests,
builds, network calls, and commits are not good hook candidates because they
are slow, side-effectful, or better left to explicit verification gates.

## Decision

Add one `PostToolUse` hook matched to `Edit|Write|MultiEdit` that runs Ruff's
formatter on changed Python files, only if Ruff is available. The hook must be
silent on non-Python files and when Ruff is absent. CI does not rely on the
hook; `make check` remains the verification gate.

## Consequences

- Agent edits are formatted consistently without a conversation reminder.
- No hidden behavior: the hook does not test, build, commit, or access networks.
- Developers without Ruff installed are unaffected.
