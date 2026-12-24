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
- `btauth payload` and `golden` build and compare bytes. They never verify signatures or
  claim to replace `bt.http_auth.verify`.
- `scan`, `fix`, `explain`, `doctor` and `mcp` never execute the project, import
  `bittensor`, open a wallet or use the network.
- `btauth probe` is the one live command. It contacts only the URL given, signs with a
  throwaway key unless the user names a wallet, and never prints keys or signatures.
  Probe only miners you operate.
- The generated local chain script refuses networks other than a local one and uses
  development keys that exist only there.
- The MCP server is read-only and confined to the directory it was started in.
- The web page sets a content security policy that allows its own origin only, and
  escapes everything it renders from pasted code.
- The GitHub Action passes inputs through environment variables, never into shell source,
  and needs only `contents: read`.
- Keep `.env` ignored; commit only `.env.example` with placeholder values.
- Review GitHub Actions permissions: workflows use `contents: read` unless a
  documented need requires more.
- Keep dependencies minimal and update only from trusted primary sources.

## Testing principles

- Tests verify actual behavior, not implementation details.
- Test CLI behavior through `CliRunner` (help text, version output, exit codes).
- Use `pytest.MonkeyPatch` for deterministic environment/version edge cases;
  do not mock a real Bittensor integration and claim it works.
- `tests/sdk/` runs against the real package. Any test that touches a chain uses isolated
  test identities and a local node, never mainnet funds or identities.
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
