# Context synchronization checklist

Load this only while applying the `project-context-maintenance` workflow.

| Change | Files to update |
| --- | --- |
| New/removed dependency | `pyproject.toml`, `uv.lock`, ADR (0003/0005/0006 as relevant), `CLAUDE.md` conventions, `docs/development.md` |
| Python support version change | ADR-0002, `pyproject.toml`, `.python-version`, CI matrix, `CLAUDE.md`, `docs/verification.md` |
| Source layout / layer boundary change | `docs/architecture.md`, `CLAUDE.md`, rules in `.claude/rules/python.md` |
| New CLI command or changed output | `README.md`, `CLAUDE.md`, `tests/test_cli.py`, `domain/capabilities.py` if a capability moved to implemented |
| Real Bittensor integration added | `bittensor-v11-engineering` verification, ADR-0006 (supersede), `docs/bittensor-references.md`, `docs/architecture.md`, `domain/capabilities.py`, `CLAUDE.md` |
| Makefile / CI change | `docs/verification.md`, `CLAUDE.md`, `.claude/rules/testing.md` |
| Hook / rule / skill change | `.claude/settings.json` or relevant `.claude/` file, `CLAUDE.md` "Skills and rules", ADR-0008 if hook policy changes |
| Security-sensitive change (auth, secrets, CI permissions) | `docs/security-and-testing-principles.md`, `.claude/rules/security.md` |

## Verification checks

- `uv run pytest tests/test_docs_links.py -q` — relative markdown links resolve.
- `wc -l CLAUDE.md` — must be under 200 lines.
- `make check` — format/lint/type/test/build gate passes.
- `git diff --cached --stat` — only intended files are staged.
- Read the diff once more for stale statements (e.g. "no SDK dependency" after
  adding one).
