# ADR-0003: Use src layout with uv and uv_build

- Status: Accepted
- Date: 2026-12-19

## Context

The project needs reproducible environments, a committed lockfile, a clean
build, and a CLI entry point. Python packaging guidance recommends a `src/`
layout to avoid importing the in-development tree accidentally. Astral's uv
documentation (uv 0.14.0) recommends `uv init --lib`, a `src/<package>/`
module, and the native `uv_build` backend.

Alternatives considered: pip + venv + setuptools (no lockfile by default);
Poetry (extra tool and config model); flat layout (weaker import isolation).

## Decision

- Use `uv` for environment, dependency, lockfile, and build commands.
- Use the `src/` layout with import package `src/subnetready/`.
- Use `uv_build>=0.14,<0.15` as the PEP 517 backend.
- Commit `uv.lock`; never commit `.venv/`.
- Keep all configuration in `pyproject.toml`.

## Consequences

- Fresh installs are deterministic from `uv.lock`.
- The CLI entry point and `py.typed` marker work with no extra config.
- `uv build` produces sdist and wheel suitable for a future PyPI publish
  (publishing is out of scope for the foundation).
