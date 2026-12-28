# Technical debt

Surveyed 2026-12-28 at 0.3.0, ranked by cost if ignored. Tools: Ruff C901/PLR0912, vulture,
coverage, an unused-selector check, `uv pip list --outdated`, `npm outdated`, `npm audit`,
`pip-audit`.

## Open

| # | Item | Evidence | Cost | Do it when |
| --- | --- | --- | --- | --- |
| 1 | `domain/pyscan.py` holds imports, inference and rewrites in one 1,500-line class | most changed engine file; `statement` and `on_call` have complexity 20 | Slower reviews. The branches are flat type switches, so the risk is low. | A rule needs state that does not fit the class |
| 2 | The btauth payload is written twice, in `domain/auth.py` and `web/src/auth.ts` | both files | They can drift. `web/tests/auth.test.ts` holds the page to the published vectors. | The inspector gains a feature; call the Python engine then |
| 3 | Typer is locked at 0.29.1 on Python 3.10 and 0.29.5 elsewhere, and Dependabot skips newer ones | later releases need Python 3.11 | No fixes from newer versions | Python 3.10 support ends |
| 4 | The demo video shows an older SDK version | `web/public/demo.mp4` shows 11.3.17 | Cosmetic | The next recording |

## Paid in 0.3.0

- Removed `domain/capabilities.py`, which nothing used, and two stale package docstrings.
- Vite 6 → 8, TypeScript 5 → 7, bittensor 11.3.17 → 11.3.18, actions pinned by commit.
- Offline coverage 86% → 93%. The rest of `btauth_probe.py` runs in `tests/sdk`.
- The web page's engine client and inspector had no tests; they have 8.
