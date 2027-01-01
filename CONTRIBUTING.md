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
- Add explicit types to public functions; mypy runs in strict mode.
- Keep dependencies minimal and justified; update `uv.lock` with any change.
- Verify Bittensor facts at primary sources; never guess APIs.
- Target Python 3.10 syntax; do not use 3.11+ only constructs.

## Security expectations

- Never commit or print wallet secrets, seed phrases, private keys, wallet
  passwords, `.env` files, or API tokens. Use isolated test identities.
- Never perform mainnet transactions in tests, examples, or CLI placeholders.
  Prefer `test` or a local node for integration work, and dry-run every mutation
  with `client.plan(...)` / `--dry-run` before submission.
- Never accept an authentication scheme from an untrusted request header. For
  `btauth/1`, pin the sender's trusted crypto scheme from server configuration.
- Hash raw request bytes before parsing; re-encoding changes the signature.
- `btauth payload` and `golden` build and compare bytes. They never verify
  signatures or claim to replace `bt.http_auth.verify`.
- `scan`, `fix`, `explain`, `doctor` and `mcp` never execute the project, import
  `bittensor`, open a wallet or use the network.
- `forge` is the one command that runs a project's code. It runs only the file the user named, in
  a separate process, and opens no wallet and no connection of its own. The MCP server never
  starts it. Do not point the crew at a live subnet, in code or in examples.
- `btauth probe` is the one live command. It contacts only the URL given, signs
  with a throwaway key unless the user names a wallet, and never prints keys or
  signatures. Probe only miners you operate.
- The generated local chain script refuses networks other than a local one and
  uses development keys that exist only there.
- The MCP server is read-only and confined to the directory it was started in.
- The web page sets a content security policy that allows its own origin only,
  and escapes everything it renders from pasted code. A dare link brings a stranger's
  code, so nothing that comes out of the Python worker is trusted: drawings go through
  `cleanDrawing`, and a dare can never save or copy a test file.
- The GitHub Action passes inputs through environment variables, never into
  shell source, and needs only `contents: read`.
- Keep `.env` ignored; commit only `.env.example` with placeholder values.
- Review GitHub Actions permissions: workflows use `contents: read` unless a
  documented need requires more.
- Keep dependencies minimal and update only from trusted primary sources.
