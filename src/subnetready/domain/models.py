"""Immutable data models shared by the analyzers, reporters, and CLI.

This module is pure: it imports only the standard library and has no I/O.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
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
        return list(Severity).index(self)


class Confidence(str, Enum):
    """How a finding was established.

    ``RESOLVED`` means the name was traced to the SDK through imports,
    constructors, or annotations. ``LIKELY`` means it rests on a naming
    convention such as ``self.subtensor``.
    """

    RESOLVED = "resolved"
    LIKELY = "likely"


@dataclass(frozen=True, slots=True)
class Edit:
    """A replacement of the UTF-8 byte range ``[start, end)`` in one file."""

    start: int
    end: int
    text: str


@dataclass(frozen=True, slots=True)
class Finding:
    """One issue located in a source file."""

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
    category: str = "legacy"
    confidence: Confidence = Confidence.RESOLVED
    edits: tuple[Edit, ...] = field(default=(), compare=False)

    @property
    def fixable(self) -> bool:
        """Return whether a mechanical rewrite is available."""
        return bool(self.edits)

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this finding."""
        return {
            "rule_id": self.rule_id,
            "title": self.title,
            "severity": self.severity.value,
            "category": self.category,
            "confidence": self.confidence.value,
            "source": self.source,
            "line": self.line,
            "column": self.column,
            "matched": self.matched,
            "message": self.message,
            "replacement": self.replacement,
            "rule_source": self.rule_source,
            "tags": list(self.tags),
            "fixable": self.fixable,
        }


@dataclass(frozen=True, slots=True)
class Issue:
    """A file that could not be analyzed, so coverage is incomplete."""

    source: str
    problem: str


@dataclass(frozen=True, slots=True)
class ScanResult:
    """Findings plus scan coverage."""

    findings: tuple[Finding, ...]
    files_scanned: int
    files_skipped: int
    issues: tuple[Issue, ...] = ()
    suppressed: int = 0
    references_checked: int = 0

    @property
    def counts(self) -> dict[str, int]:
        """Return finding counts by severity value."""
        counts = {severity.value: 0 for severity in Severity}
        for finding in self.findings:
            counts[finding.severity.value] += 1
        return counts

    def with_findings(self, findings: tuple[Finding, ...]) -> "ScanResult":
        """Return the same scan with a different set of findings."""
        return replace(self, findings=findings)

    def at_or_above(self, threshold: Severity) -> int:
        """Return how many findings are at least as urgent as ``threshold``."""
        return sum(1 for item in self.findings if item.severity.rank <= threshold.rank)

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this result."""
        return {
            "schema_version": 2,
            "findings": [finding.as_dict() for finding in self.findings],
            "files_scanned": self.files_scanned,
            "files_skipped": self.files_skipped,
            "suppressed": self.suppressed,
            "references_checked": self.references_checked,
            "issues": [{"source": i.source, "problem": i.problem} for i in self.issues],
            "counts": self.counts,
            "fixable": sum(1 for finding in self.findings if finding.fixable),
        }


def sort_findings(findings: Iterable[Finding]) -> tuple[Finding, ...]:
    """Order findings by severity, then file, position, and rule."""
    return tuple(
        sorted(
            findings,
            key=lambda f: (f.severity.rank, f.source, f.line, f.column, f.rule_id),
        )
    )


__all__ = [
    "Confidence",
    "Edit",
    "Finding",
    "Issue",
    "ScanResult",
    "Severity",
    "sort_findings",
]
