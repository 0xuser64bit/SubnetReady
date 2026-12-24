---
paths:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "pyproject.toml"
---

# Python rules

- Target Python 3.10 syntax; do not use 3.11+ only constructs.
- Keep `domain/` pure: stdlib only, no I/O, no third-party imports.
- External I/O belongs in `integrations/` or `infrastructure/` only.
- Add explicit type annotations to all public functions; mypy runs in strict mode.
- Prefer `dataclass(frozen=True, slots=True)` for immutable data.
- Use `pathlib.Path`, not `os.path`, for new filesystem code.
- Use standard `logging`, never `print`, for diagnostics in library code (CLI
  output via Rich is fine).
- Keep modules small and single-purpose; avoid speculative abstractions.
- After editing Python files, rely on the format hook and `make check`.
- Import `bittensor` only inside functions in `integrations/` (ADR-0011), never at module
  level or inside `TYPE_CHECKING`.
