# SubnetReady — Product Brief

## Identity

SubnetReady is a developer infrastructure toolkit for the Bittensor SDK v11.
It is Python-first, CLI-oriented, open-source, and local-first. It is built
for solo developers shipping subnets and for AI coding agents that need a
stable, verifiable foundation to work against.

## Eventual capabilities (planned, not implemented)

1. **v11-compatible subnet starter** — scaffold a subnet project whose code,
   dependencies, and examples are correct for v11 from day one.
2. **SDK compatibility and migration diagnostics** — inspect a project and
   report v10-era assumptions that break on v11, with official-documentation
   backed remediation.
3. **Miner–validator HTTP authentication conformance testing** — exercise the
   v11 `btauth/1` signed-request wire format using `bt.http_auth`, with isolated
   test identities and no mainnet traffic.
4. **Localnet integration testing** — verify a subnet against a local Bittensor
   node, with Docker used only where a local chain genuinely requires it.
5. **GitHub Actions readiness checks** — reusable CI checks that validate a
   subnet project against v11 requirements.

## Scope of the current repository

**This repository currently contains the engineering foundation only.** None
of the five capabilities above are implemented. The foundation provides:

- an installable Python package with a `src/` layout;
- a minimal CLI with `--help` and `--version`;
- reproducible dependency and environment management via `uv`;
- formatting, linting, type checking, and tests in one command;
- GitHub Actions verification aligned with local commands;
- architecture, ADRs, security principles, and verified SDK references;
- Claude Code project context, rules, skills, and one deterministic hook.

## Success criteria for the foundation

A fresh developer can clone, install, understand, run, test, check, and build
the project without conversation history. A new Claude Code session can do the
same from `CLAUDE.md` and `docs/` alone. See `README.md` and
`docs/verification.md` for the exact commands.

## Anti-goals

- No paid APIs, hosted infrastructure, databases, or frontend applications.
- No AI runtime dependency; Claude Code is a development tool, not a shipped
  runtime component.
- No unnecessary services, frameworks, or abstraction layers.
- No outdated v10 assumptions presented as current API.
- No wallet secrets, seed phrases, private keys, or mainnet transactions.
- No mocks that claim a real Bittensor integration works.
