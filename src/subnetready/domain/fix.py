"""Apply mechanical rewrites, and prove each one before keeping it.

A rewrite is kept only if the new text still parses, resolves findings, and
introduces no finding that was not there before. Because the same engine checks
v11 names and signatures, a wrong rewrite is rejected rather than shipped.
"""

from bisect import bisect_left, insort
from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from itertools import islice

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
    edits: list[Edit] = []  # Sorted and free of overlaps, so only neighbours can clash.
    for finding in findings:
        fresh = [edit for edit in finding.edits if not _contains(edits, edit)]
        if finding.edits and not any(_clashes(edits, edit) for edit in fresh):
            chosen.append(finding)
            for edit in fresh:
                insort(edits, edit, key=_position)
    return chosen, edits


def _position(edit: Edit) -> tuple[int, int]:
    return edit.start, edit.end


def _contains(edits: list[Edit], edit: Edit) -> bool:
    index = bisect_left(edits, _position(edit), key=_position)
    return index < len(edits) and edits[index] == edit


def _clashes(edits: list[Edit], new: Edit) -> bool:
    """Return whether ``new`` overlaps an edit, or rewrites the same span differently."""
    index = bisect_left(edits, _position(new), key=_position)
    if index and edits[index - 1].end > new.start:
        return True
    for old in islice(edits, index, None):
        if _position(old) == _position(new):
            return True
        if old.start >= new.end:
            return False
        if old.end > new.start:
            return True
    return False


def _signature(findings: Iterable[Finding]) -> Counter[tuple[str, str]]:
    # A v10 call that ignored its response still ignores it after the rewrite:
    # that is worth reporting afterwards, not a reason to reject the rewrite.
    return Counter(
        (finding.rule_id, finding.message)
        for finding in findings
        if finding.rule_id != "ignored-result"
    )


def _acceptable(
    source: str, text: str, before: tuple[Finding, ...], ignore: Collection[str]
) -> bool:
    """Return whether ``text`` parses and adds no new class of problem."""
    if source.lower().endswith(PYTHON_SUFFIXES):
        try:
            parse(text)
        except SyntaxError:
            return False
    after = scan_content(text, source=source, ignore=ignore)
    return len(after) <= len(before) and not (_signature(after) - _signature(before))


def fix_content(text: str, *, source: str, ignore: Collection[str] = ()) -> FixResult:
    """Rewrite everything mechanical in one file, to a fixed point.

    Findings of the rules in ``ignore`` are neither rewritten nor reported.
    """
    bom = BOM if text.startswith(BOM) else ""
    current = text.removeprefix(BOM)
    applied: list[Finding] = []
    rejected: set[tuple[str, str, int]] = set()
    for _ in range(_MAX_ROUNDS):
        findings = scan_content(current, source=source, ignore=ignore)
        candidates = [f for f in findings if (f.rule_id, f.matched, f.line) not in rejected]
        chosen, edits = _select(candidates)
        if not chosen:
            break
        updated = apply_edits(current, edits)
        if updated == current:
            break  # Nothing would change, so nothing was rewritten.
        if _acceptable(source, updated, findings, ignore):
            current = updated
            applied.extend(chosen)
            continue
        # The batch failed: keep only the rewrites that stand on their own.
        progress = False
        for finding in chosen:
            alone = apply_edits(current, finding.edits)
            if not progress and _acceptable(source, alone, findings, ignore):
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
        remaining=scan_content(current, source=source, ignore=ignore),
    )


__all__ = ["FixResult", "apply_edits", "fix_content"]
