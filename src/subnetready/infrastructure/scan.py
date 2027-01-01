"""Filesystem adapter: walk a project, analyze it, and write fixes back.

All filesystem I/O lives here; the domain layer remains pure.
"""

import fnmatch
import os
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from subnetready.domain.catalog import get_rule_index
from subnetready.domain.fix import FixResult, fix_content
from subnetready.domain.models import Finding, Issue, ScanResult, sort_findings
from subnetready.domain.pyscan import count_references, describe_error
from subnetready.domain.rules import PYTHON_SUFFIXES, analyze, is_suppressed
from subnetready.domain.text import split_lines

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

EXCLUDED_DIRS: frozenset[str] = frozenset(
    {
        ".git", ".hg", ".venv", "venv", "env", "node_modules", "dist", "build",
        "site-packages", "__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache",
        ".tox", ".nox", ".eggs", ".cache", ".direnv",
    }
)  # fmt: skip
SCANNABLE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".py", ".pyi", ".toml", ".txt", ".in", ".md", ".mdx", ".rst", ".cfg", ".ini",
        ".yml", ".yaml", ".sh", ".bash", ".zsh", ".service",
    }
)  # fmt: skip
# ``.env`` itself is never opened: it may hold real secrets.
SCANNABLE_NAMES = (
    "Makefile", "Dockerfile", "Dockerfile.*", "*.Dockerfile", "Pipfile", "Procfile", "justfile",
    ".env.example", ".env.sample", ".env.template", "ecosystem*.js", "ecosystem*.json",
)  # fmt: skip
MAX_FILE_BYTES = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ScanConfig:
    """Options from ``[tool.subnetready]`` merged with the command line."""

    exclude: tuple[str, ...] = ()
    ignore: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True, slots=True)
class FixRun:
    """The files that changed or still need work, and those that were not read."""

    results: tuple[FixResult, ...]
    issues: tuple[Issue, ...]
    unwritten: bool = False


class ConfigError(ValueError):
    """``[tool.subnetready]`` does not say what the user thinks it says."""


def read_settings(root: Path) -> tuple[Path, dict[str, Any]]:
    """Return ``[tool.subnetready]`` from a project's ``pyproject.toml``, and where it is."""
    path = (root if root.is_dir() else root.parent) / "pyproject.toml"
    try:
        payload: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return path, {}
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        msg = f"cannot read {path}: {error}"
        raise ConfigError(msg) from error
    tool = payload.get("tool", {})
    table = tool.get("subnetready", {}) if isinstance(tool, dict) else {}
    if not isinstance(table, dict):
        msg = f"{path}: tool.subnetready must be a table"
        raise ConfigError(msg)
    return path, table


def load_config(root: Path) -> ScanConfig:
    """Read the scanner's settings from the project's ``pyproject.toml``."""
    path, table = read_settings(root)
    if unknown := sorted(set(table) - {"exclude", "ignore", "forge"}):
        msg = f"{path}: unknown setting in [tool.subnetready]: {', '.join(unknown)}"
        raise ConfigError(msg)
    ignore = _strings(path, table, "ignore")
    if unknown := sorted(set(ignore) - set(get_rule_index())):
        msg = f"{path}: unknown rule in ignore: {', '.join(unknown)}"
        raise ConfigError(msg)
    return ScanConfig(exclude=_strings(path, table, "exclude"), ignore=frozenset(ignore))


def _strings(path: Path, table: dict[str, Any], key: str) -> tuple[str, ...]:
    value = table.get(key, [])
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        msg = f"{path}: {key} in [tool.subnetready] must be a list of strings"
        raise ConfigError(msg)
    return tuple(value)


def _is_scannable(path: Path) -> bool:
    return path.suffix.lower() in SCANNABLE_SUFFIXES or any(
        fnmatch.fnmatch(path.name, pattern) for pattern in SCANNABLE_NAMES
    )


def _is_excluded(relative: str, patterns: tuple[str, ...]) -> bool:
    return any(
        fnmatch.fnmatch(relative, pattern) or relative.startswith(pattern.rstrip("/*") + "/")
        for pattern in patterns
    )


def iter_files(root: Path) -> Iterator[Path]:
    """Yield files below ``root`` in a stable order, pruning vendored directories."""
    if root.is_file():
        yield root
        return
    for directory, names, files in os.walk(root, followlinks=False):
        # A virtualenv may have any name; its marker file does not change.
        names[:] = sorted(
            name
            for name in names
            if name not in EXCLUDED_DIRS and not (Path(directory) / name / "pyvenv.cfg").exists()
        )
        for name in sorted(files):
            yield Path(directory) / name


def relative_name(path: Path, root: Path) -> str:
    """Return the path shown in findings."""
    return path.name if root.is_file() else path.relative_to(root).as_posix()


def _sources(
    root: Path, config: ScanConfig, issues: list[Issue], skipped: list[str]
) -> Iterator[tuple[Path, str, str]]:
    for path in iter_files(root):
        name = relative_name(path, root)
        if (
            path.is_symlink()
            or not path.is_file()
            or not _is_scannable(path)
            or _is_excluded(name, config.exclude)
        ):
            skipped.append(name)
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                skipped.append(name)
                issues.append(Issue(name, f"larger than {MAX_FILE_BYTES // 1024} KiB"))
                continue
            # newline="" keeps CRLF files byte-exact for the fixer.
            with path.open(encoding="utf-8", newline="") as handle:
                yield path, name, handle.read()
        except UnicodeDecodeError:
            skipped.append(name)
            issues.append(Issue(name, "not valid UTF-8"))
        except OSError as error:
            skipped.append(name)
            issues.append(Issue(name, error.strerror or "unreadable"))


def _configures_verifier(name: str, text: str) -> bool:
    """Return whether this file sets the project's trusted signature scheme."""
    return name.endswith(PYTHON_SUFFIXES) and "configure_verifier(" in text


def scan_path(root: Path, config: ScanConfig | None = None) -> ScanResult:
    """Scan every supported file under ``root``, which may be a single file.

    Files that cannot be analyzed are listed as issues instead of aborting the
    scan, so incomplete coverage is always visible.
    """
    root = root.resolve()
    if not root.exists():
        msg = f"scan path does not exist: {root}"
        raise FileNotFoundError(msg)
    config = config or load_config(root)
    findings: list[Finding] = []
    issues: list[Issue] = []
    skipped: list[str] = []
    scanned = suppressed = references = 0
    configures_verifier = False
    for _, name, text in _sources(root, config, issues, skipped):
        scanned += 1
        configures_verifier |= _configures_verifier(name, text)
        try:
            found = analyze(text, source=name)
        except SyntaxError as error:
            issues.append(Issue(name, f"does not parse: {describe_error(error)}"))
            continue
        if name.endswith(PYTHON_SUFFIXES) and "bittensor" in text:
            references += count_references(text)
        lines = split_lines(text)
        for finding in found:
            if finding.rule_id in config.ignore or is_suppressed(finding, lines):
                suppressed += 1
            else:
                findings.append(finding)
    if configures_verifier:
        # One startup call covers every ``verify`` in the project.
        findings = [f for f in findings if f.rule_id != "auth-unpinned-scheme"]
    return ScanResult(
        findings=sort_findings(findings),
        files_scanned=scanned,
        files_skipped=len(skipped),
        issues=tuple(issues),
        suppressed=suppressed,
        references_checked=references,
    )


def fix_path(root: Path, *, write: bool, config: ScanConfig | None = None) -> FixRun:
    """Fix every file under ``root``; files are only written when ``write`` is set.

    Honors the same configuration as :func:`scan_path`, so nothing is rewritten
    that a scan would not report.
    """
    root = root.resolve()
    config = config or load_config(root)
    results: list[FixResult] = []
    issues: list[Issue] = []
    unwritten = False
    sources = list(_sources(root, config, issues, []))
    ignore = set(config.ignore)
    if any(_configures_verifier(name, text) for _, name, text in sources):
        ignore.add("auth-unpinned-scheme")
    for path, name, text in sources:
        try:
            result = fix_content(text, source=name, ignore=ignore)
        except SyntaxError as error:
            issues.append(Issue(name, f"does not parse: {describe_error(error)}"))
            continue
        if write and result.changed:
            try:
                with path.open("w", encoding="utf-8", newline="") as handle:
                    handle.write(result.after)
            except OSError as error:
                issues.append(Issue(name, f"cannot write: {error.strerror}"))
                unwritten = True
                continue
        if result.changed or result.remaining:
            results.append(result)
    return FixRun(tuple(results), tuple(issues), unwritten)


__all__ = [
    "EXCLUDED_DIRS",
    "MAX_FILE_BYTES",
    "ConfigError",
    "FixRun",
    "ScanConfig",
    "fix_path",
    "iter_files",
    "load_config",
    "scan_path",
]
