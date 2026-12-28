"""Entry point of the analysis engine: route text to the right analyzer.

Everything here is pure, so the same code runs in the CLI, in CI, in the MCP
server, and unmodified inside the browser playground.
"""

import contextlib
import re
from collections.abc import Collection, Iterable
from dataclasses import replace

from subnetready.domain.catalog import Rule, get_rules
from subnetready.domain.models import Finding, sort_findings
from subnetready.domain.pyscan import iter_python_blocks, scan_python
from subnetready.domain.text import BOM, split_lines
from subnetready.domain.textscan import scan_environment, scan_text

PYTHON_SUFFIXES = (".py", ".pyi")
_IGNORE = re.compile(r"subnetready:\s*ignore(?:\[(?P<rules>[\w\s,-]+)\])?")


def is_suppressed(finding: Finding, lines: list[str]) -> bool:
    """Return whether the finding's line carries an ignore comment for it."""
    if not 0 < finding.line <= len(lines):
        return False
    match = _IGNORE.search(lines[finding.line - 1])
    if match is None:
        return False
    rules = match.group("rules")
    return rules is None or finding.rule_id in {rule.strip() for rule in rules.split(",")}


def analyze(text: str, *, source: str = "<text>") -> tuple[Finding, ...]:
    """Return every finding, including suppressed ones.

    Raises ``SyntaxError`` when ``source`` names a Python file that does not
    parse. Text of unknown type is treated as Python if it parses, and is also
    checked for pins, variables, and commands. Positions ignore a leading BOM.
    """
    text = text.removeprefix(BOM)
    lowered = source.lower()
    if lowered.endswith(PYTHON_SUFFIXES):
        findings = [*scan_python(text, source=source), *scan_environment(text, source=source)]
        if lowered.rsplit("/", 1)[-1] == "setup.py":
            findings += scan_text(text, source=source)
    elif source == "<text>":
        findings = list(scan_text(text, source=source))
        with contextlib.suppress(SyntaxError):
            findings += scan_python(text, source=source)
    else:
        findings = list(scan_text(text, source=source))
        if lowered.endswith((".md", ".mdx")):
            findings += _scan_markdown_python(text, source)
    unique = {(item.rule_id, item.line, item.column): item for item in findings}
    return sort_findings(unique.values())


def _scan_markdown_python(text: str, source: str) -> Iterable[Finding]:
    """Check fenced Python blocks in documentation; fragments are skipped."""
    for first_line, code in iter_python_blocks(text):
        try:
            findings = scan_python(code, source=source)
        except SyntaxError:
            continue
        for finding in findings:
            yield replace(finding, line=finding.line + first_line - 1, edits=())


def scan_content(
    text: str, *, source: str = "<text>", ignore: Collection[str] = ()
) -> tuple[Finding, ...]:
    """Scan one file's text and return its findings, most urgent first.

    ``ignore`` holds the ids of rules the project has turned off.
    """
    lines = split_lines(text)
    return tuple(
        finding
        for finding in analyze(text, source=source)
        if finding.rule_id not in ignore and not is_suppressed(finding, lines)
    )


__all__ = ["Rule", "analyze", "get_rules", "is_suppressed", "scan_content"]
