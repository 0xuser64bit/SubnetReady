---
paths:
  - "**/*.py"
  - "**/*.md"
  - ".github/**"
  - ".claude/**"
  - "pyproject.toml"
---

# Security rules

- Never print, log, or commit wallet secrets, seed phrases, private keys,
  wallet passwords, `.env` files, tokens, or `.claude/settings.local.json`.
- Never perform mainnet transactions or use mainnet identities in tests,
  examples, or CLI placeholders. Use isolated test identities only.
- For future `btauth/1` work: hash raw request bytes before parsing; pin the
  sender's trusted crypto scheme from server configuration, never from the
  `X-Bittensor-Crypto` request header.
- Keep GitHub Actions `permissions` minimal (`contents: read` by default).
- Add no new runtime dependency without a documented reason and a lockfile
  update; avoid hosted services, databases, paid APIs, and AI runtimes.
- Treat `.claude/settings.json` hooks as trusted code: deterministic, local,
  silent, no network, no tests/builds/commits.
- If a change touches authentication, secrets, CI permissions, or dependencies,
  update `docs/security-and-testing-principles.md` in the same commit.
