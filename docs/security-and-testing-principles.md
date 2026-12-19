# Security and Testing Principles

## Security by default

- Never commit or print wallet secrets, seed phrases, private keys, wallet
  passwords, `.env` files, or API tokens. Use isolated test identities.
- Never perform mainnet transactions in tests, examples, or CLI placeholders.
  Prefer `test` or a local node for future integration work, and dry-run every
  mutation with `client.plan(...)` / `--dry-run` before submission.
- Never accept an authentication scheme from an untrusted request header. For
  `btauth/1`, pin the sender's trusted crypto scheme from server configuration.
- Hash raw request bytes before parsing; re-encoding changes the signature.
- SubnetReady's btauth tool is a payload inspector: it never accepts, stores, or
  prints signatures, private keys, or wallet material, and it never claims to
  replace `bt.http_auth.verify`. Real verification stays server-side with
  trusted sender schemes.
- The scanner is static analysis only. It reads source text and never executes
  the scanned project or imports `bittensor`.
- Keep `.env` ignored; commit only `.env.example` with placeholder values.
- Review GitHub Actions permissions: workflows use `contents: read` unless a
  documented need requires more.
- Keep dependencies minimal and update only from trusted primary sources.

## Testing principles

- Tests verify actual behavior, not implementation details.
- Test CLI behavior through `CliRunner` (help text, version output, exit codes).
- Use `pytest.MonkeyPatch` for deterministic environment/version edge cases;
  do not mock a real Bittensor integration and claim it works.
- Any future Bittensor test must use isolated test identities and `test`/
  localnet endpoints, never mainnet funds or identities.
- Prefer a failing test before implementation (TDD) for non-trivial behavior.
- One assertion per behavior where practical; descriptive test names.
- Keep tests fast and offline; `make check` must work without network or chain.

## Verification principles

- `make check` is the single local gate: format check, lint, typecheck, tests,
  build.
- CI runs the same command on every supported test matrix version.
- A claim of "done" requires command output as evidence, not assumption.
- Documentation that describes behavior must be covered by the documentation
  link test or a behavior test where applicable.
