---
paths:
  - "tests/**/*.py"
  - "Makefile"
  - ".github/workflows/**"
---

# Testing rules

- Write tests that verify observable behavior, not implementation details.
- Test the CLI through `typer.testing.CliRunner`; assert exit codes and output.
- Use `pytest.MonkeyPatch` for deterministic environment/version edge cases.
- Never mock a real Bittensor integration and claim it works. Tests that need the real
  package go in `tests/sdk/`; use isolated identities and a local node only.
- Keep tests offline, fast, and deterministic; no network, chain, or mainnet.
- Use descriptive test names; one behavior per test where practical.
- Run `uv run pytest` (or `make test`) after changes; `make check` is the gate.
- CI runs Python 3.10 and 3.12. Avoid version-specific test assumptions; if a
  test must be skipped, give a precise reason and keep `filterwarnings = error`
  meaningful.
