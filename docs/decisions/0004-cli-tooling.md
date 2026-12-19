# ADR-0004: Typer and Rich for the CLI

- Status: Accepted
- Date: 2026-12-19

## Context

SubnetReady is CLI-oriented. The CLI must provide clear help and version
output with minimal code and no custom parsing framework. Bittensor 11.x itself
declares `typer` and `rich` as dependencies, so these are familiar to the
target audience.

Alternatives: argparse (stdlib but verbose for subcommands and help); click
(capable, but Typer adds type-driven signatures); questionary/inquirer (not
needed, no interactive prompts in the foundation).

## Decision

Use Typer for command structure and Rich for output. Expose `subnetready` and
`python -m subnetready` entry points. Implement only `--version`, `--help`, and
a `diagnose` placeholder that states it is not yet implemented.

## Consequences

- Minimal, maintainable CLI surface for the foundation.
- No fake product behavior: the placeholder never pretends to run diagnostics.
- Runtime dependencies stay at two small, well-established packages.
