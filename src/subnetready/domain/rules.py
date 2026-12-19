"""Pure v10-to-v11 migration rule engine.

Rules are loaded from the checked JSON catalog and applied to text. This module
has no filesystem or network I/O so the same logic can be reused by the CLI and
by tests.
"""

import json
import re
from dataclasses import dataclass
from importlib.resources import files

from subnetready.domain.models import Finding, Severity

_CATALOG_PACKAGE = "subnetready.data"
_CATALOG_NAME = "rules.json"


@dataclass(frozen=True, slots=True)
class Rule:
    """A single migration rule compiled from the JSON catalog."""

    id: str
    title: str
    severity: Severity
    pattern: re.Pattern[str]
    message: str
    replacement: str
    source: str
    tags: tuple[str, ...]


def _load_catalog() -> tuple[Rule, ...]:
    resource = files(_CATALOG_PACKAGE).joinpath(_CATALOG_NAME)
    payload: dict[str, object] = json.loads(resource.read_text(encoding="utf-8"))
    raw_rules = payload["rules"]
    if not isinstance(raw_rules, list):
        msg = "rules.json: 'rules' must be a list"
        raise TypeError(msg)

    rules: list[Rule] = []
    seen: set[str] = set()
    for raw in raw_rules:
        if not isinstance(raw, dict):
            msg = "rules.json: each rule must be an object"
            raise TypeError(msg)
        rule_id = str(raw["id"])
        if rule_id in seen:
            msg = f"rules.json: duplicate rule id {rule_id!r}"
            raise ValueError(msg)
        seen.add(rule_id)
        rules.append(
            Rule(
                id=rule_id,
                title=str(raw["title"]),
                severity=Severity(str(raw["severity"])),
                pattern=re.compile(str(raw["pattern"])),
                message=str(raw["message"]),
                replacement=str(raw["replacement"]),
                source=str(raw["source"]),
                tags=tuple(str(tag) for tag in raw.get("tags", ())),
            )
        )
    return tuple(rules)


_RULES: tuple[Rule, ...] = _load_catalog()


def get_rules() -> tuple[Rule, ...]:
    """Return all compiled rules from the checked catalog."""
    return _RULES


def scan_content(text: str, *, source: str = "<text>") -> tuple[Finding, ...]:
    """Scan source text and return deterministic, severity-ranked findings.

    Each rule yields at most one finding per source line, using the first match
    on that line. Findings are ordered by severity, then catalog order, then by
    source line and column.
    """
    findings: list[Finding] = []
    for rule in _RULES:
        for line_number, line in enumerate(text.splitlines(), start=1):
            match = rule.pattern.search(line)
            if match is None:
                continue
            findings.append(
                Finding(
                    rule_id=rule.id,
                    title=rule.title,
                    severity=rule.severity,
                    source=source,
                    line=line_number,
                    column=match.start() + 1,
                    matched=match.group(0),
                    message=rule.message,
                    replacement=rule.replacement,
                    rule_source=rule.source,
                    tags=rule.tags,
                )
            )

    catalog_order = {rule.id: index for index, rule in enumerate(_RULES)}
    findings.sort(
        key=lambda finding: (
            finding.severity.rank,
            catalog_order[finding.rule_id],
            finding.line,
            finding.column,
        )
    )
    return tuple(findings)


__all__ = ["Rule", "get_rules", "scan_content"]
