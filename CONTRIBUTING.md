# Contributing to SubnetReady

## Scope

SubnetReady asks whether a subnet's work, code and signatures are real, and answers by trying to
get past the check. Good contributions:

- teach a forger a new trick, or bring a forger with a trade nobody has yet;
- add a rule with an official source, or remove a false positive;
- follow a new SDK release.

[docs/architecture.md](docs/architecture.md) explains how to add a trick and how to add a rule. A
report needs only the snippet and the SDK version.

A hole in somebody else's subnet does not belong in an issue here. Tell its owners in private, and
send us the trick without their name.

## Development setup

```bash
uv sync
make check
```

See [docs/development.md](docs/development.md) for the full workflow, commands, CI
details and release checks.

## Commit conventions

Use Conventional Commits with a coherent unit of work per commit:

- `docs:` — documentation and reference material.
- `build:` — packaging, dependencies, lockfile, CLI bootstrap.
- `test:` — tests and quality tooling.
- `ci:` — GitHub Actions and automation config.
- `chore:` — repository maintenance.
- `feat:` / `fix:` — product behavior.

Every commit must:

1. Have one objective and touch only related files.
2. Run the relevant verification (`make check` for code changes).
3. Include a reviewed diff (`git diff --cached`) before committing.
4. Update documentation affected by the change in the same commit.
5. Never include unrelated pre-existing changes or alter Git identity.

## Test-driven development

For non-trivial behavior, write a failing test first, confirm it fails, then
implement the minimal code that passes. Tests verify observable behavior. Do
not add tests that merely restate implementation details.

## Testing expectations

- Test the CLI through `typer.testing.CliRunner`; assert exit codes and output.
- Use `pytest.MonkeyPatch` for deterministic environment/version edge cases;
  never mock a real Bittensor integration and claim it works.
- `tests/sdk/` runs against the real package. Any test that touches a chain uses
  isolated test identities and a local node, never mainnet funds or identities.
- Keep tests fast and offline; `make check` must work without network or chain.
- Use descriptive test names; one behavior per test where practical.
- CI runs Python 3.10, 3.12 and 3.14. Avoid version-specific assumptions; keep
  `filterwarnings = error` meaningful.
- Documentation that describes behavior must be covered by the documentation
  link test or a behavior test where applicable.

## Quality expectations

- `make check` must pass before a commit is considered complete, and `make test-browser`
  after a change to the page.
- Keep `domain/` pure; external I/O stays in `integrations/` or `infrastructure/`.
- Add explicit types to public functions; mypy runs in strict mode. Target Python 3.10 syntax.
- Keep dependencies minimal and justified; update `uv.lock` with any change.
- Verify Bittensor facts at primary sources; never guess APIs.

## Security expectations

The [security model](docs/architecture.md#security-model) says what each command may touch. A change
must keep it true. Beyond that:

- Never commit or print wallet secrets, seed phrases, private keys or tokens. Tests and examples use
  throwaway identities and a local node, never mainnet.
- Do not point the crew at a live subnet, in code or in examples.
- Nothing that comes out of the page's Python worker is trusted: drawings go through `cleanDrawing`,
  text is escaped, and a dare can never save or copy a test file.
- Workflows use `contents: read`, pin actions by commit, and pass inputs through the environment.
