# Contributing to SubnetReady

## Scope

SubnetReady checks Bittensor v11 code against the real SDK. Good contributions add a
rule with an official source, remove a false positive, or follow a new SDK release.
[docs/architecture.md](docs/architecture.md) explains how to add a rule. A false positive
report needs only the snippet and the SDK version.

## Development setup

```bash
uv sync
make check
```

See `docs/development.md` for the full workflow and `docs/verification.md` for
exact commands.

## Commit conventions

Use Conventional Commits with a coherent unit of work per commit:

- `docs:` — documentation, ADRs, reference material.
- `build:` — packaging, dependencies, lockfile, CLI bootstrap.
- `test:` — tests and quality tooling.
- `ci:` — GitHub Actions and automation config.
- `chore(ai):` — Claude Code context, rules, skills, hooks.
- `feat:` / `fix:` — product behavior.

Every commit must:

1. Have one objective and touch only related files.
2. Run the relevant verification (`make check` for code changes).
3. Include a reviewed diff (`git diff --cached`) before committing.
4. Update documentation/context affected by the change in the same commit.
5. Never include unrelated pre-existing changes or alter Git identity.

## Test-driven development

For non-trivial behavior, write a failing test first, confirm it fails, then
implement the minimal code that passes. Tests verify observable behavior. Do
not add tests that merely restate implementation details.

## Quality expectations

- `make check` must pass before a commit is considered complete.
- Keep `domain/` pure; external I/O stays in `integrations/` or `infrastructure/`.
- Add explicit types; mypy runs in strict mode.
- Keep dependencies minimal and justified; update `uv.lock` with any change.
- Verify Bittensor facts at primary sources; never guess APIs.

## Security expectations

- No wallet secrets, seed phrases, private keys, or `.env` files in commits.
- No mainnet transactions or mainnet identities in tests/examples.
- No mocks that claim a real Bittensor integration works.
- Keep CI permissions minimal and review dependency updates.

See `docs/security-and-testing-principles.md` for the full policy.

## Claude Code contributors

If you use Claude Code in this repo, read `CLAUDE.md` first. After any change
that could make context stale, apply the `project-context-maintenance` skill.
For Bittensor-related work, apply `bittensor-v11-engineering`.
