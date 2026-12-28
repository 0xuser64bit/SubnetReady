"""Apply mechanical rewrites, and prove each one before keeping it.

A rewrite is kept only if the new text still parses, resolves findings, and
introduces no finding that was not there before. Because the same engine checks
v11 names and signatures, a wrong rewrite is rejected rather than shipped.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from subnetready.domain.models import Edit, Finding
from subnetready.domain.pyscan import parse
from subnetready.domain.rules import PYTHON_SUFFIXES, scan_content
from subnetready.domain.text import BOM

_MAX_ROUNDS = 12


@dataclass(frozen=True, slots=True)
class FixResult:
    """The outcome of fixing one file."""

    source: str
    before: str
    after: str
    applied: tuple[Finding, ...]
    remaining: tuple[Finding, ...]

    @property
    def changed(self) -> bool:
        """Return whether the text changed."""
        return self.before != self.after


def apply_edits(text: str, edits: Iterable[Edit]) -> str:
    """Apply non-overlapping byte-range edits."""
    data = text.encode("utf-8")
    for edit in sorted(edits, key=lambda e: (e.start, e.end), reverse=True):
        data = data[: edit.start] + edit.text.encode("utf-8") + data[edit.end :]
    return data.decode("utf-8")


def _select(findings: Iterable[Finding]) -> tuple[list[Finding], list[Edit]]:
    """Pick findings whose edits do not overlap; the rest wait for the next round."""
    chosen: list[Finding] = []
    edits: list[Edit] = []
    for finding in findings:
        fresh = [edit for edit in finding.edits if edit not in edits]
        clash = any(
            (new.start < old.end and old.start < new.end)
            or (new.start == old.start and new.end == old.end and new.text != old.text)
            for new in fresh
            for old in edits
        )
        if finding.edits and not clash:
            chosen.append(finding)
            edits.extend(fresh)
    return chosen, edits


def _signature(findings: Iterable[Finding]) -> Counter[tuple[str, str]]:
    # A v10 call that ignored its response still ignores it after the rewrite:
    # that is worth reporting afterwards, not a reason to reject the rewrite.
    return Counter(
        (finding.rule_id, finding.message)
        for finding in findings
        if finding.rule_id != "ignored-result"
    )


def _acceptable(source: str, text: str, before: tuple[Finding, ...]) -> bool:
    """Return whether ``text`` parses and adds no new class of problem."""
    if source.lower().endswith(PYTHON_SUFFIXES):
        try:
            parse(text)
        except SyntaxError:
            return False
    after = scan_content(text, source=source)
    return len(after) <= len(before) and not (_signature(after) - _signature(before))


def fix_content(text: str, *, source: str) -> FixResult:
    """Rewrite everything mechanical in one file, to a fixed point."""
    bom = BOM if text.startswith(BOM) else ""
    current = text.removeprefix(BOM)
    applied: list[Finding] = []
    rejected: set[tuple[str, str, int]] = set()
    for _ in range(_MAX_ROUNDS):
        findings = scan_content(current, source=source)
        candidates = [f for f in findings if (f.rule_id, f.matched, f.line) not in rejected]
        chosen, edits = _select(candidates)
        if not chosen:
            break
        updated = apply_edits(current, edits)
        if updated == current:
            break  # Nothing would change, so nothing was rewritten.
        if _acceptable(source, updated, findings):
            current = updated
            applied.extend(chosen)
            continue
        # The batch failed: keep only the rewrites that stand on their own.
        progress = False
        for finding in chosen:
            alone = apply_edits(current, finding.edits)
            if not progress and _acceptable(source, alone, findings):
                current, progress = alone, True
                applied.append(finding)
            elif not progress:
                rejected.add((finding.rule_id, finding.matched, finding.line))
        if not progress and not rejected:
            break
    return FixResult(
        source=source,
        before=text,
        after=bom + current,
        applied=tuple(applied),
        remaining=scan_content(current, source=source),
    )


__all__ = ["FixResult", "apply_edits", "fix_content"]
