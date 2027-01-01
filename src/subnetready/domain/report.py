"""Render scan results for machines: SARIF, GitHub annotations, and Markdown."""

import difflib
import hashlib
import io
import posixpath
from collections import Counter
from collections.abc import Iterable
from urllib.parse import quote

from subnetready.domain.catalog import get_rules
from subnetready.domain.models import Finding, ScanResult, Severity

_SARIF_LEVEL = {
    Severity.CRITICAL: "error",
    Severity.HIGH: "error",
    Severity.MEDIUM: "warning",
    Severity.LOW: "note",
}
_SECURITY_SEVERITY = {
    Severity.CRITICAL: "9.0",
    Severity.HIGH: "7.0",
    Severity.MEDIUM: "5.0",
    Severity.LOW: "2.0",
}
_ANNOTATION = {"error": "error", "warning": "warning", "note": "notice"}
PROJECT_URL = "https://github.com/0xuser64bit/subnetready"


def plural(count: int, noun: str) -> str:
    """Return ``1 file`` or ``2 files``."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def fingerprint(finding: Finding) -> str:
    """Identify a finding independently of its line, so edits elsewhere keep it stable."""
    key = "\0".join((finding.rule_id, finding.source, finding.matched, finding.message))
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def new_findings(findings: Iterable[Finding], baseline: Iterable[str]) -> tuple[list[Finding], int]:
    """Split off findings already accepted in a baseline; return the rest and the count."""
    remaining = Counter(baseline)
    fresh: list[Finding] = []
    known = 0
    for finding in findings:
        key = fingerprint(finding)
        if remaining[key] > 0:
            remaining[key] -= 1
            known += 1
        else:
            fresh.append(finding)
    return fresh, known


def to_sarif(result: ScanResult, *, version: str, base: str = "") -> dict[str, object]:
    """Return a SARIF 2.1.0 log for GitHub code scanning and other consumers.

    ``base`` leads from the repository root to the scanned directory, because
    findings name files relative to what was scanned.
    """
    rules = get_rules()
    index = {rule.id: position for position, rule in enumerate(rules)}
    seen: Counter[str] = Counter()
    results: list[dict[str, object]] = []
    for finding in result.findings:
        key = fingerprint(finding)
        seen[key] += 1
        results.append(
            {
                "ruleId": finding.rule_id,
                "ruleIndex": index[finding.rule_id],
                "level": _SARIF_LEVEL[finding.severity],
                "message": {"text": f"{finding.message} Fix: {finding.replacement}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": quote(posixpath.join(base, finding.source)),
                                "uriBaseId": "%SRCROOT%",
                            },
                            "region": {
                                "startLine": finding.line,
                                "startColumn": finding.column,
                            },
                        }
                    }
                ],
                "partialFingerprints": {"subnetready/v1": f"{key}:{seen[key]}"},
            }
        )
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "SubnetReady",
                        "version": version,
                        "informationUri": PROJECT_URL,
                        "rules": [
                            {
                                "id": rule.id,
                                "name": rule.title,
                                "shortDescription": {"text": rule.title},
                                "fullDescription": {"text": rule.message},
                                "help": {"text": rule.replacement},
                                "helpUri": rule.source,
                                "defaultConfiguration": {"level": _SARIF_LEVEL[rule.severity]},
                                "properties": {
                                    "tags": [rule.category, *rule.tags],
                                    "security-severity": _SECURITY_SEVERITY[rule.severity],
                                }
                                if rule.category == "security"
                                else {"tags": [rule.category, *rule.tags]},
                            }
                            for rule in rules
                        ],
                    }
                },
                "results": results,
                "columnKind": "unicodeCodePoints",
            }
        ],
    }


def _escape(text: str, *, prop: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return text.replace(":", "%3A").replace(",", "%2C") if prop else text


def annotation(level: str, *, file: str, line: int, title: str, message: str) -> str:
    """Return one GitHub Actions workflow command."""
    return (
        f"::{level} file={_escape(file, prop=True)},line={line},"
        f"title={_escape(title, prop=True)}::{_escape(message)}"
    )


def to_github(result: ScanResult, *, base: str = "") -> str:
    """Return GitHub Actions workflow commands, one annotation per finding.

    ``base`` is the same as for :func:`to_sarif`.
    """
    lines = []
    for finding in result.findings:
        path = posixpath.join(base, finding.source)
        level = _ANNOTATION[_SARIF_LEVEL[finding.severity]]
        lines.append(
            f"::{level} file={_escape(path, prop=True)},line={finding.line},"
            f"col={finding.column},title={_escape(finding.title, prop=True)}::"
            f"{_escape(f'{finding.message} Fix: {finding.replacement} [{finding.rule_id}]')}"
        )
    return "\n".join(lines)


def table_cell(text: str) -> str:
    """Escape text for a cell of a Markdown table."""
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(result: ScanResult) -> str:
    """Return a Markdown report suitable for a pull request or job summary."""
    counts = ", ".join(f"{count} {name}" for name, count in result.counts.items() if count)
    lines = [
        "# SubnetReady report",
        "",
        f"{plural(len(result.findings), 'finding')} in {plural(result.files_scanned, 'file')}"
        + (f": {counts}." if counts else "."),
        "",
    ]
    if result.findings:
        lines += ["| Severity | Location | Problem | v11 |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {f.severity.value} | `{f.source}:{f.line}` | {table_cell(f.message)} "
            f"([{f.rule_id}]({f.rule_source})) | {table_cell(f.replacement)} |"
            for f in result.findings
        ]
        lines.append("")
    if result.issues:
        lines += ["## Not analyzed", ""]
        lines += [f"- `{issue.source}`: {issue.problem}" for issue in result.issues]
        lines.append("")
    return "\n".join(lines)


def unified_diff(before: str, after: str, name: str) -> str:
    """Return the change to one file as a unified diff that ``git apply`` accepts."""
    lines = difflib.unified_diff(
        io.StringIO(before, newline="\n").readlines(),
        io.StringIO(after, newline="\n").readlines(),
        f"a/{name}",
        f"b/{name}",
    )
    # Git needs to be told when the last line of a file has no line break.
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines
    )


__all__ = [
    "annotation",
    "fingerprint",
    "new_findings",
    "plural",
    "table_cell",
    "to_github",
    "to_markdown",
    "to_sarif",
    "unified_diff",
]
