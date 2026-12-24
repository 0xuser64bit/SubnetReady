"""Rule metadata and the curated migration map.

``data/rules.json`` is the single source of rule text for the CLI, SARIF
output, the MCP server, and the web playground.
"""

from dataclasses import asdict, dataclass
from functools import lru_cache
from typing import Any

from subnetready.domain.models import Confidence, Edit, Finding, Severity
from subnetready.domain.surface import load_json


@dataclass(frozen=True, slots=True)
class Rule:
    """One rule's metadata. Detection logic lives in the analyzers."""

    id: str
    title: str
    severity: Severity
    category: str
    message: str
    replacement: str
    source: str
    tags: tuple[str, ...]
    example: str

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable mapping."""
        return {**asdict(self), "severity": self.severity.value, "tags": list(self.tags)}


@lru_cache(maxsize=1)
def get_rule_index() -> dict[str, Rule]:
    """Return rules by id, in catalog order."""
    rules: dict[str, Rule] = {}
    for raw in load_json("rules.json")["rules"]:
        rule = Rule(
            id=raw["id"],
            title=raw["title"],
            severity=Severity(raw["severity"]),
            category=raw["category"],
            message=raw["message"],
            replacement=raw["replacement"],
            source=raw["source"],
            tags=tuple(raw["tags"]),
            example=raw["example"],
        )
        if rule.id in rules:
            msg = f"rules.json: duplicate rule id {rule.id!r}"
            raise ValueError(msg)
        rules[rule.id] = rule
    return rules


def get_rules() -> tuple[Rule, ...]:
    """Return every rule in catalog order."""
    return tuple(get_rule_index().values())


@lru_cache(maxsize=1)
def get_migrations() -> dict[str, Any]:
    """Return the curated v10→v11 rewrites that the guide's tables cannot express."""
    return load_json("migrations.json")


def make_finding(
    rule_id: str,
    *,
    source: str,
    line: int,
    column: int,
    matched: str,
    message: str | None = None,
    replacement: str | None = None,
    rule_source: str | None = None,
    confidence: Confidence = Confidence.RESOLVED,
    edits: tuple[Edit, ...] = (),
) -> Finding:
    """Build a finding, falling back to the rule's own text."""
    rule = get_rule_index()[rule_id]
    return Finding(
        rule_id=rule.id,
        title=rule.title,
        severity=rule.severity,
        category=rule.category,
        source=source,
        line=line,
        column=column,
        matched=matched,
        message=message or rule.message,
        replacement=replacement or rule.replacement,
        rule_source=rule_source or rule.source,
        tags=rule.tags,
        confidence=confidence,
        edits=edits,
    )


__all__ = ["Rule", "get_migrations", "get_rule_index", "get_rules", "make_finding"]
