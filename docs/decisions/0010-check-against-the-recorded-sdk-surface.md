# ADR-0010: Check against the recorded SDK surface

**Status:** Accepted (2026-12-24)

## Context

The first version matched 13 regular expressions for v10 names. It could not see
aliases, reported names inside strings and comments, and had nothing to say about v11
code, which is where mistakes now happen.

## Decision

Record the public API of the released `bittensor` wheel as data, resolve references in
the user's code with `ast`, and compare the two. Generate the data with a script and
compare it with the real package in CI. Take replacements from the official migration
guide.

## Consequences

- Invented names and arguments are found without a rule for each.
- The checker still needs no `bittensor` install, so it stays fast and runs anywhere,
  including a browser.
- Results are tied to one SDK release. A weekly workflow reports drift.
- Rule ids `legacy-query-api`, `legacy-get-balance`, `legacy-balance-unit` and
  `legacy-result-handling` are gone; broader rules cover them.
