---
name: project-context-maintenance
description: Keep architecture docs, ADRs, dependency decisions, and Claude Code context synchronized with actual code changes. Use after changing dependencies, versions, architecture, CLI surface, verification workflow, or AI configuration.
---

# Project Context Maintenance

This repository is designed so a fresh Claude Code session can understand it
from files alone. That only holds if context changes with code. Use this skill
at the end of any change that could make documentation stale.

## When to use

- Adding/removing/upgrading a dependency or changing Python support.
- Changing source layout, layer boundaries, or public interfaces.
- Adding/renaming a CLI command or capability.
- Changing `Makefile`, CI workflow, hooks, rules, or skills.
- Landing a real Bittensor integration or changing SDK facts/version.

## Workflow

1. **Diff first.** Run `git diff --cached` (or `git status` + `git diff`) and
   list which files changed.
2. **Map to context** using `references/context-checklist.md`. For each changed
   area, decide which context files must change.
3. **Update in the same commit.** Never leave documentation drift for later:
   - `CLAUDE.md` — only high-signal rules/commands; keep under 200 lines.
   - `docs/architecture.md` — structure, layering, extension rules.
   - `docs/decisions/` — new ADR for architectural/dependency/version changes;
     supersede old ADRs rather than rewriting history.
   - `docs/bittensor-references.md` — SDK facts/versions (use the
     `bittensor-v11-engineering` skill to verify).
   - `domain/capabilities.py` — capability status changes.
   - `README.md` / `docs/development.md` / `docs/verification.md` — commands.
   - `.claude/` — rules, skills, hooks when agent behavior changes.
4. **Check links.** `tests/test_docs_links.py` fails on broken relative links.
5. **Verify.** Run `make check` and inspect the final diff before committing.

## Rules

- Do not dump technical detail into `CLAUDE.md`; link to docs instead.
- Do not create duplicate documentation in multiple places; one source of truth.
- Do not "update context" by restating unchanged facts.
- Keep ADRs short and decision-focused.
- No new hook/MCP/multi-agent system without a verified requirement.

## Progressive reference

- `references/context-checklist.md` — change-type → files-to-update table and
  the exact link/verification checks.
