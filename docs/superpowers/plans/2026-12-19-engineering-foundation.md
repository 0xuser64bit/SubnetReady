# SubnetReady Engineering Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Establish a reproducible, installable, well-documented Python foundation and Claude Code context for SubnetReady; no product features.

**Architecture:** `src/` layout with a thin Typer/Rich CLI over a pure domain layer and documented integration/infrastructure boundaries. `uv` + `uv_build` manage environments, lockfile, and builds; Ruff, pytest, and mypy are configured in `pyproject.toml` and run identically locally and in CI.

**Tech Stack:** Python 3.10–3.14, uv 0.14, uv_build, Typer, Rich, Ruff, pytest, mypy, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-19-engineering-foundation-design.md`

## Global Constraints

- Package name `subnetready`; import name `subnetready`; initial version `0.1.0`.
- `requires-python = ">=3.10,<3.15"` (verified v11 support window).
- Only runtime dependencies: `typer>=0.12,<1`; `rich>=13,<14`. No `bittensor` dependency in the foundation.
- Dev dependencies via `[dependency-groups]`: pytest, Ruff, mypy, and type stubs.
- Commit lockfile `uv.lock`; never commit `.venv/`, caches, or secrets.
- Conventional commits, one coherent task per commit. No push, publish, or remote changes.
- Never encode v10 APIs as current; never claim a real Bittensor integration exists.
- No wallet secrets, seed phrases, private keys, mainnet transactions, or mocks of real integrations.

## Review Focus

- Clean-environment reproducibility: a fresh clone must install and run with only `uv sync --all-groups` (task 2 lockfile + task 9 docs; test: CI job and `uv run subnetready --version`).
- Version reporting correctness: `--version` must match installed distribution metadata and work from source without install (task 2; test: `test_version_falls_back_when_distribution_missing` with `pytest.MonkeyPatch`).
- CLI behavior contract: `--help` lists `diagnose`, `--version` prints `subnetready 0.1.0`, unknown commands fail with non-zero exit (task 2; tests via `CliRunner`).
- No accidental SDK dependency: importing the package must not import `bittensor` (task 2; test: `test_import_does_not_require_bittensor`).
- Docs/context drift: ADRs and `CLAUDE.md` must describe the files that actually exist (task 6; test: documentation links resolve via a repo-check test).

---

### Task 1: Establish project brief and architecture

**Files:**
- Create: `docs/superpowers/specs/2026-12-19-engineering-foundation-design.md`
- Create: `docs/superpowers/plans/2026-12-19-engineering-foundation.md`
- Create: `docs/product-brief.md`
- Create: `docs/architecture.md`
- Create: `docs/decisions/0001-record-architecture-decisions.md`
- Create: `docs/decisions/0002-python-and-bittensor-versions.md`
- Create: `docs/decisions/0003-package-layout-and-build-backend.md`
- Create: `docs/decisions/0004-cli-tooling.md`
- Create: `docs/decisions/0005-testing-and-static-analysis.md`
- Create: `docs/decisions/0006-bittensor-is-not-a-foundation-dependency.md`
- Create: `docs/decisions/0007-docker-deferred-until-localnet.md`
- Create: `docs/decisions/0008-single-deterministic-format-hook.md`
- Create: `docs/bittensor-references.md`
- Create: `docs/security-and-testing-principles.md`
- Create: `README.md`

- [x] **Step 1: Write design and plan documents**

Already written at the paths above. They record the approved design and the exact task breakdown.

- [x] **Step 2: Write product brief, architecture, ADRs, references, principles, README**

Already written. They describe foundation scope only, with verified primary-source references and explicit non-goals.

- [x] **Step 3: Verify documentation is internally consistent**

Run: `grep -R "v10" docs | head -20`
Expected: only migration context (never presented as current API).

- [x] **Step 4: Commit**

```bash
git init
git add docs README.md
git commit -m "docs: establish project brief and architecture"
```

Note: `git init` is part of this task because the repository was empty.

---

### Task 2: Bootstrap Python package and CLI

**Files:**
- Create: `pyproject.toml`
- Create: `.python-version`
- Create: `.gitignore`
- Create: `README.md` (modify: add install/run quickstart)
- Create: `src/subnetready/__init__.py`
- Create: `src/subnetready/__main__.py`
- Create: `src/subnetready/cli/__init__.py`
- Create: `src/subnetready/cli/app.py`
- Create: `src/subnetready/domain/__init__.py`
- Create: `src/subnetready/domain/version.py`
- Create: `src/subnetready/domain/capabilities.py`
- Create: `src/subnetready/integrations/__init__.py`
- Create: `src/subnetready/infrastructure/__init__.py`

**Interfaces:**
- Produces: `subnetready.__version__: str`
- Produces: `subnetready.domain.version.get_version() -> str` (distribution metadata with `"0.1.0"` fallback).
- Produces: `subnetready.domain.capabilities.PLANNED_CAPABILITIES: tuple[Capability, ...]`, `Capability` dataclass with `name: str` and `summary: str`.
- Produces: `subnetready.cli.app.app: typer.Typer`, `version_callback(value: bool) -> None`, `main() -> None`.

- [ ] **Step 1: Write `pyproject.toml` with project metadata, dependencies, dependency groups, entry point, and tool configuration placeholders**

Include `[project]` name/version/description/readme/requires-python/license, `[project.scripts] subnetready = "subnetready.cli.app:main"`, `[dependency-groups] dev = [...]`, `[build-system] requires = ["uv_build>=0.14,<0.15"] backend = "uv_build"`, and `[tool.ruff]`, `[tool.ruff.lint]`, `[tool.mypy]`, `[tool.pytest.ini_options]`. Runtime deps `typer>=0.12,<1` and `rich>=13,<14`. Dev deps `pytest>=8,<10`, `ruff>=0.14,<1`, `mypy>=1.11,<3`, `types-click`, `pytest-cov`.

- [ ] **Step 2: Create `.python-version` and `.gitignore`**

`.python-version` pins `3.12` (locally available, inside v11 support window). `.gitignore` must ignore `.venv/`, `__pycache__/`, `*.py[cod]`, `*.egg-info/`, `dist/`, `build/`, `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.coverage`, `htmlcov/`, `.DS_Store`, and allow `.env.example` while ignoring `.env`.

- [ ] **Step 3: Implement `domain/version.py` and `domain/capabilities.py`**

`get_version()` uses `importlib.metadata.version("subnetready")` and falls back to `"0.1.0"` on `PackageNotFoundError`. `PLANNED_CAPABILITIES` lists the four planned product capabilities as data only, with a module docstring stating none are implemented in the foundation.

- [ ] **Step 4: Implement package init, CLI, and `__main__.py`**

`__init__.py` exports `__version__ = get_version()`. `cli/app.py` defines a Typer app with `version_callback` using `typer.Option("--version", callback=..., is_eager=True, expose_value=False)` and a `diagnose` command that prints "not yet implemented" via Rich and exits 0 without pretending to check anything. `main()` calls `app()`. `__main__.py` calls `main()`.

- [ ] **Step 5: Add install/run quickstart to `README.md`**

Show `uv sync --all-groups`, `uv run subnetready --help`, `uv run subnetready --version`, and `uv run python -m subnetready --version`. State that Bittensor SDK integration is planned, not present.

- [ ] **Step 6: Generate lockfile and verify the CLI**

Run: `uv lock && uv sync --all-groups && uv run subnetready --version && uv run subnetready --help && uv run python -m subnetready --version`
Expected: version prints `subnetready 0.1.0`; help lists `diagnose`; module invocation works.

- [ ] **Step 7: Inspect diff and commit**

```bash
git add pyproject.toml .python-version .gitignore README.md src uv.lock
git diff --cached --stat
git commit -m "build: bootstrap Python package and CLI"
```

---

### Task 3: Establish testing and code quality tooling

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/test_version.py`
- Create: `tests/test_cli.py`
- Create: `tests/test_imports.py`
- Create: `tests/test_docs_links.py`
- Create: `Makefile`

**Interfaces:**
- Consumes: `subnetready.__version__`, `subnetready.domain.version.get_version`, `subnetready.cli.app.app`.
- Produces: `make test`, `make lint`, `make format`, `make typecheck`, `make check` (check = format check + lint + typecheck + test + build).

- [ ] **Step 1: Write failing tests first**

`tests/test_version.py`: `test_version_matches_metadata()` (`__version__ == get_version()`), `test_version_falls_back_when_distribution_missing()` (patch `importlib.metadata.version` to raise `PackageNotFoundError`, assert `"0.1.0"`).
`tests/test_cli.py`: `test_help_lists_diagnose()`, `test_version_option()`, `test_diagnose_is_placeholder()` (result output contains "not yet implemented").
`tests/test_imports.py`: `test_import_does_not_require_bittensor()` (assert `"bittensor" not in sys.modules` after fresh import in subprocess).
`tests/test_docs_links.py`: `test_documented_paths_exist()` (parse `README.md` and `docs/**/*.md` markdown links; assert every relative path exists).

- [ ] **Step 2: Run tests to verify they pass against the task-2 implementation**

Run: `uv run pytest -q`
Expected: PASS. If a test fails, fix the implementation in task 2 before committing.

- [ ] **Step 3: Add the `Makefile` with local development commands**

Targets: `install`, `format`, `format-check`, `lint`, `typecheck`, `test`, `build`, `check`. Each target invokes `uv run` so local and CI commands match exactly. `check` depends on `format-check lint typecheck test build`.

- [ ] **Step 4: Run the full quality gate and inspect diff**

Run: `make check`
Expected: formatting stable, Ruff clean, mypy clean, all tests pass, `dist/` contains sdist + wheel.

- [ ] **Step 5: Commit**

```bash
git add tests Makefile
git commit -m "test: establish testing and code quality tooling"
```

---

### Task 4: Add automated verification workflow

**Files:**
- Create: `.github/workflows/verify.yml`
- Create: `.github/dependabot.yml`

**Interfaces:**
- Consumes: `Makefile` targets and `uv.lock`.
- Produces: CI job `verify` that runs `make check` on Python 3.10 and 3.12.

- [ ] **Step 1: Write the workflow**

`on: push` and `pull_request`. Job matrix `python-version: ["3.10", "3.12"]`. Steps: checkout (`actions/checkout@v4`), install uv (`astral-sh/setup-uv@v5`, `enable-cache: true`), set `.python-version` from matrix, `uv sync --all-groups --python ${{ matrix.python-version }}`, `make check`. Add `permissions: contents: read`. Add a concurrency group to cancel superseded runs.

- [ ] **Step 2: Add Dependabot for GitHub Actions and uv**

Weekly updates for `github-actions` and `uv` ecosystems. No auto-merge.

- [ ] **Step 3: Validate workflow YAML locally**

Run: `uv run python -c "import yaml, pathlib; yaml.safe_load(pathlib.Path('.github/workflows/verify.yml').read_text()); print('ok')"`
Expected: `ok`. (PyYAML is already a transitive dependency; if missing, use `python -c` with a minimal parser or `ruby -e` — do not add a dependency just for this.)

- [ ] **Step 4: Commit**

```bash
git add .github
git commit -m "ci: add automated verification workflow"
```

---

### Task 5: Establish Claude Code context and skills

**Files:**
- Create: `CLAUDE.md`
- Create: `.claude/settings.json`
- Create: `.claude/rules/python.md`
- Create: `.claude/rules/testing.md`
- Create: `.claude/rules/security.md`
- Create: `.claude/skills/bittensor-v11-engineering/SKILL.md`
- Create: `.claude/skills/bittensor-v11-engineering/references/v11-api-map.md`
- Create: `.claude/skills/project-context-maintenance/SKILL.md`
- Create: `.claude/skills/project-context-maintenance/references/context-checklist.md`
- Create: `.claude/agents/README.md`

**Interfaces:**
- Consumes: `docs/*`, ADRs, `pyproject.toml`, `Makefile`.
- Produces: Root `CLAUDE.md` under 200 lines; two skills with concise frontmatter and progressively loaded references; three contextual rules; one deterministic hook.

- [ ] **Step 1: Write `CLAUDE.md`**

Sections: identity, scope (foundation only), architecture map, commands, conventions, constraints, critical rules, where to find deeper knowledge, definition of done. Keep under 200 lines. Link to docs rather than duplicating them.

- [ ] **Step 2: Write rules and skills**

Rules use `paths:` frontmatter for Python, tests, and security-sensitive files. Skills use `name`/`description` frontmatter; `bittensor-v11-engineering` instructs: fetch official docs, inspect actual SDK interfaces, reject v10 assumptions, never invent APIs, verify against `bt.intents.list_tools()` / `bt.reads.list_reads()` when SDK installed. `project-context-maintenance` instructs updating docs/ADRs when code or dependencies change. References hold the detail (progressive disclosure).

- [ ] **Step 3: Add one deterministic hook and settings**

`.claude/settings.json` defines a `PostToolUse` hook with matcher `Edit|Write|MultiEdit` running `.claude/hooks/format-python.sh`, which checks `command -v ruff` and formats only files ending in `.py` passed via stdin JSON `tool_input.file_path`. It must exit 0 silently when Ruff is unavailable or the file is not Python. No network, test, or commit hooks.

- [ ] **Step 4: Validate context files**

Run: `uv run python -c "import json,pathlib; json.loads(pathlib.Path('.claude/settings.json').read_text()); print('ok')"` and `wc -l CLAUDE.md`
Expected: `ok`; line count under 200.

- [ ] **Step 5: Commit**

```bash
git add CLAUDE.md .claude
git commit -m "chore(ai): establish Claude Code context and skills"
```

---

### Task 6: Establish contributor and development workflows

**Files:**
- Create: `CONTRIBUTING.md`
- Create: `docs/development.md`
- Create: `docs/verification.md`
- Create: `CHANGELOG.md`
- Modify: `README.md` (link contributor docs)
- Modify: `docs/architecture.md` (add "how to extend" section referencing the two-layer boundary)

**Interfaces:**
- Consumes: `Makefile`, CI workflow, ADRs, Claude Code context.
- Produces: Complete fresh-developer path covering all eight definition-of-done items.

- [ ] **Step 1: Write contributor and development docs**

`CONTRIBUTING.md`: commit conventions, task sizing, TDD expectations, "no fake integration" rule, secret handling. `docs/development.md`: environment setup, adding a dependency (`uv add`), running quality gates, project structure tour. `docs/verification.md`: exact local commands and their CI equivalents; how to interpret failures; build artifact check. `CHANGELOG.md`: keep a `Unreleased` section with "Foundation established".

- [ ] **Step 2: Add extension guidance to architecture and README links**

Document the rule: CLI functions call domain functions; domain never imports CLI or SDK; integrations/infrastructure are the only places external I/O belongs; add a new capability through `domain/capabilities.py` first.

- [ ] **Step 3: Run the documentation link test and full gate**

Run: `make check`
Expected: PASS, including `tests/test_docs_links.py` after the new docs are added.

- [ ] **Step 4: Commit**

```bash
git add CONTRIBUTING.md CHANGELOG.md README.md docs
git commit -m "docs: establish contributor and development workflows"
```

---

## Self-review

- Each spec goal maps to Tasks 1–6.
- Each task ends with an independently verifiable command and a single commit.
- Types are consistent across tasks (`get_version`, `Capability`, `app`, `main`).
- Review Focus items each have a test or CI step: reproducibility (Task 4), version fallback (Task 3), CLI contract (Task 3), no-SDK import (Task 3), docs drift (Task 3 + 6).
- The plan is shorter than the code+docs it describes; no task contains a full program transcript.
