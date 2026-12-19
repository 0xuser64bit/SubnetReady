# ADR-0002: Python and Bittensor version policy

- Status: Accepted
- Date: 2026-12-19

## Context

The repository had no version policy. Bittensor v11 is the required target and
v10 APIs must never be treated as current. Bittensor 11.3.15 declares
`requires-python = ">=3.10,<3.15"` on PyPI and the official migration guide
confirms the same support window. Local interpreters 3.10 and 3.12 are
available; the system default is 3.9 and is unsupported.

## Decision

- Declare `requires-python = ">=3.10,<3.15"`.
- Pin local development to Python 3.12 in `.python-version`.
- Test in CI against 3.10 and 3.12, the lowest supported minor and a stable
  mid-window version.
- Document Bittensor as `>=11,<12` for future integration work; do not add it
  as a dependency in the foundation.
- Re-verify PyPI metadata and official docs before any dependency bump; update
  this ADR and `docs/bittensor-references.md` in the same commit.

## Consequences

- Unsupported Python 3.9 fails early at install time.
- Adding Python 3.13/3.14 to CI can be done later without changing the
  declared support window.
- Version changes are deliberate and evidence-backed, not incidental.
