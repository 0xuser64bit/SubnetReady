"""Filesystem scanning adapter for the migration doctor.

All filesystem I/O lives here; the domain layer remains pure. The scanner walks
text files under a root, applies the pure rule engine, and returns a
:class:`~subnetready.domain.models.ScanResult`.
"""

import json
from importlib.resources import files
from pathlib import Path

from subnetready.domain.models import Finding, ScanResult
from subnetready.domain.rules import scan_content

DEFAULT_EXCLUDED_DIRS: tuple[str, ...] = (
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "dist",
    "build",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".eggs",
)

SCANNABLE_SUFFIXES: frozenset[str] = frozenset(
    {
        ".py",
        ".pyi",
        ".toml",
        ".txt",
        ".md",
        ".cfg",
        ".ini",
        ".yml",
        ".yaml",
        ".sh",
        ".json",
        ".requirements",
    }
)

MAX_FILE_BYTES = 512 * 1024


def load_catalog(name: str) -> dict[str, object]:
    """Load a checked JSON catalog from the installed package."""
    resource = files("subnetready.data").joinpath(name)
    payload: dict[str, object] = json.loads(resource.read_text(encoding="utf-8"))
    return payload


def _is_scannable(path: Path) -> bool:
    if path.suffix in SCANNABLE_SUFFIXES:
        return True
    return path.name in {"Makefile", "Dockerfile", "requirements.txt", ".env.example"}


def scan_path(
    root: Path,
    *,
    exclude: tuple[str, ...] = DEFAULT_EXCLUDED_DIRS,
) -> ScanResult:
    """Scan all scannable text files under ``root``.

    ``root`` may be a directory or a single file. Unreadable, binary, or oversized
    files are skipped rather than aborting the scan. Findings and visited files
    are sorted for deterministic output.
    """
    root = root.resolve()
    if root.is_file():
        paths = [root]
    elif root.is_dir():
        paths = sorted(path for path in root.rglob("*") if path.is_file())
    else:
        msg = f"scan path does not exist: {root}"
        raise FileNotFoundError(msg)

    excluded = set(exclude)
    findings: list[Finding] = []
    files_scanned = 0
    files_skipped = 0

    for path in paths:
        if any(part in excluded for part in path.parts):
            files_skipped += 1
            continue
        # The catalog files contain legacy pattern strings by definition; they
        # are rule definitions, not project code under migration.
        if path.parent.name == "data" and path.suffix == ".json":
            files_skipped += 1
            continue
        if not _is_scannable(path):
            files_skipped += 1
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                files_skipped += 1
                continue
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            files_skipped += 1
            continue

        files_scanned += 1
        if root.is_file():
            relative = path.name
        else:
            try:
                relative = path.relative_to(root).as_posix()
            except ValueError:
                relative = str(path)
        findings.extend(scan_content(text, source=relative))

    findings.sort(
        key=lambda finding: (
            finding.severity.rank,
            finding.source,
            finding.line,
            finding.rule_id,
            finding.column,
        )
    )
    return ScanResult(
        findings=tuple(findings),
        files_scanned=files_scanned,
        files_skipped=files_skipped,
    )


__all__ = [
    "DEFAULT_EXCLUDED_DIRS",
    "MAX_FILE_BYTES",
    "SCANNABLE_SUFFIXES",
    "load_catalog",
    "scan_path",
]
