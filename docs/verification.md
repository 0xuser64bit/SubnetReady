# Verification

`make check` is the single verification gate. It runs the exact same steps
locally and in GitHub Actions, so a local pass should reproduce in CI.

## Local commands

```bash
make check
```

This runs, in order:

| Step | Command | What it proves |
| --- | --- | --- |
| Format check | `uv run ruff format --check src tests` | Code matches the configured Ruff format. |
| Lint | `uv run ruff check src tests` | No enabled lint violations. |
| Typecheck | `uv run mypy` | Strict type checking passes on `src` and `tests`. |
| Tests | `uv run pytest` | Behavior tests pass. |
| Build | `uv build` | sdist and wheel build into `dist/`. |

Run individual steps with `make format-check`, `make lint`, `make typecheck`,
`make test`, and `make build`. Apply formatting with `make format`.

## CI equivalent

`.github/workflows/verify.yml` runs on push and pull request:

- Matrix: Python 3.10 and 3.12.
- `astral-sh/setup-uv@v5` provisions uv and the matrix Python, with lockfile caching.
- The job exports `UV_PYTHON=<matrix version>` so **every** `uv` invocation uses
  the matrix interpreter. This is essential: `.python-version` pins 3.12, and
  without `UV_PYTHON`, `uv run` inside `make check` would silently recreate the
  environment as 3.12 and the 3.10 leg would not actually test 3.10.
- `uv sync --all-groups --frozen` installs exactly from `uv.lock`.
- `make check` runs the same gate as local development.

To reproduce a matrix leg locally:

```bash
UV_PYTHON=3.10 uv sync --all-groups --frozen
UV_PYTHON=3.10 make check
```

CI uses `permissions: contents: read` and cancels superseded runs via a
concurrency group.

## Verifying the distributable

After `make build`:

```bash
unzip -l dist/subnetready-0.1.0-py3-none-any.whl
```

The wheel should contain the `subnetready` package, `py.typed`, the checked
JSON catalogs under `subnetready/data/`, and the `LICENSE` in
`*.dist-info/licenses/`. The sdist contains source, docs, tests, web assets,
and configuration. Building is the last gate; publishing is handled by the
GitHub push and Vercel deploy workflow.

## Interpreting failures

- **Format check fails:** run `make format`, then review the diff.
- **Lint fails:** fix the reported rule; do not disable rules globally without
  an ADR.
- **Typecheck fails:** add precise annotations; do not use `Any` to silence.
- **Tests fail:** reproduce with `uv run pytest -q`; fix behavior, not the test
  expectation, unless the test is wrong.
- **Docs link test fails:** a relative Markdown link points to a missing file;
  add the file or fix the link.
- **Build fails:** usually stale metadata; run `uv lock` and `uv sync --all-groups`.

## Product smoke checks

Beyond `make check`, verify the shipped behavior directly:

```bash
uv run subnetready doctor --json
uv run subnetready scan src --json          # expects zero findings on this repo
uv run subnetready btauth golden --scheme ed25519
cd web && npm install && npm run build
```

The golden command must show body hash
`341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc` and
`Golden vector match: yes`.

## Definition of done

A change is done only when `make check` passes, the staged diff has been
reviewed, and affected context files are updated in the same commit. See
`CLAUDE.md` and the `project-context-maintenance` skill.
