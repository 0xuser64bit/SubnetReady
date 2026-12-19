# ADR-0005: pytest, Ruff, and mypy in one verification command

- Status: Accepted
- Date: 2026-12-19

## Context

The foundation needs tests that verify behavior, consistent formatting, linting,
and static type safety. Local commands and CI must match. A solo founder
should not maintain four overlapping formatting tools.

Alternatives: black + isort + flake8 (three tools); pyright (would require a
Node.js toolchain); no type checker (weakens the "type safety" requirement).

## Decision

- `pytest` for tests, with `CliRunner` for CLI behavior and behavior-focused
  assertions (no mocks of real integrations).
- `ruff` for linting and formatting, configured in `pyproject.toml`.
- `mypy` for static type checking with strict-ish settings.
- A `Makefile` exposes `format`, `format-check`, `lint`, `typecheck`, `test`,
  `build`, and `check`; every target uses `uv run`.
- `make check` is the single verification gate used locally and in CI.

## Consequences

- One mental model for quality: `make check`.
- CI failures reproduce locally with the same command.
- Adding a new check means updating both the Makefile and CI workflow in the
  same commit.
