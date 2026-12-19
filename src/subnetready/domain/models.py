"""Immutable data models shared by the migration scanner and CLI.

This module is pure: it imports only the standard library and has no I/O.
"""

from dataclasses import dataclass
from enum import Enum


class Severity(str, Enum):
    """Finding severity, ordered from most to least urgent."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        """Return a numeric rank where lower values are more urgent."""
        return {
            Severity.CRITICAL: 0,
            Severity.HIGH: 1,
            Severity.MEDIUM: 2,
            Severity.LOW: 3,
        }[self]


@dataclass(frozen=True, slots=True)
class Finding:
    """One migration issue located in a source file."""

    rule_id: str
    title: str
    severity: Severity
    source: str
    line: int
    column: int
    matched: str
    message: str
    replacement: str
    rule_source: str
    tags: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this finding."""
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "severity": self.severity.value,
            "source": self.source,
            "line": self.line,
            "column": self.column,
            "matched": self.matched,
            "message": self.message,
            "replacement": self.replacement,
            "rule_source": self.rule_source,
            "tags": list(self.tags),
        }


@dataclass(frozen=True, slots=True)
class ScanResult:
    """Findings plus lightweight scan statistics."""

    findings: tuple[Finding, ...]
    files_scanned: int
    files_skipped: int

    @property
    def counts(self) -> dict[str, int]:
        """Return finding counts by severity value."""
        counts = {severity.value: 0 for severity in Severity}
        for finding in self.findings:
            counts[finding.severity.value] += 1
        return counts

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this result."""
        return {
            "findings": [finding.as_dict() for finding in self.findings],
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "counts": self.counts,
        }


__all__ = ["Finding", "ScanResult", "Severity"]
