# Claude Code subagents

This directory holds project-specific subagent definitions (Markdown files with
frontmatter). It is intentionally empty in the foundation: no independent
specialist reviewer or researcher has a recurring job yet that the two project
skills and normal review flow do not already cover.

Add a subagent here only when a genuinely independent context is valuable,
for example a dedicated Bittensor-v11 reviewer that reads the official docs
before judging an integration. Do not create an artificial multi-agent
orchestration system.

When adding one, update `CLAUDE.md` and `docs/architecture.md` in the same
commit (see the `project-context-maintenance` skill).
