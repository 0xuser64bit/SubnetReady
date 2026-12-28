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


def _select(findings: Iterable[Finding]) -> list[Finding]:
    """Pick findings whose edits do not overlap; the rest wait for the next round."""
    chosen: list[Finding] = []
    edits: list[Edit] = []  # Sorted and free of overlaps, so only neighbours can clash.
    for finding in findings:
        fresh = [edit for edit in finding.edits if not _contains(edits, edit)]
        if finding.edits and not any(_clashes(edits, edit) for edit in fresh):
            chosen.append(finding)
            for edit in fresh:
                insort(edits, edit, key=_position)
    return chosen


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


def _identity(finding: Finding) -> tuple[str, str, int]:
    return finding.rule_id, finding.matched, finding.line


def _provable(
    source: str,
    text: str,
    chosen: list[Finding],
    before: tuple[Finding, ...],
    ignore: Collection[str],
    rejected: set[tuple[str, str, int]],
) -> list[Finding]:
    """Return the findings whose edits can be applied together.

    A batch that fails is halved until the rewrite to blame stands alone, so one
    bad rewrite costs a few extra checks instead of the rest of the file. Rewrites
    that fail alone are added to ``rejected``.
    """
    edits = {edit for finding in chosen for edit in finding.edits}
    updated = apply_edits(text, edits)
    if updated != text and _acceptable(source, updated, before, ignore):
        return chosen
    if len(chosen) < 2:
        rejected.update(map(_identity, chosen))
        return []
    middle = len(chosen) // 2
    first = _provable(source, text, chosen[:middle], before, ignore, rejected)
    second = _provable(source, text, chosen[middle:], before, ignore, rejected)
    if not first or not second:
        return first or second
    # Each half is fine alone; keep both only if they are also fine together.
    edits = {edit for finding in (*first, *second) for edit in finding.edits}
    together = _acceptable(source, apply_edits(text, edits), before, ignore)
    return [*first, *second] if together else first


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
        # Leaving out what failed gives a rewrite that overlaps it a turn.
        chosen = _select(f for f in findings if _identity(f) not in rejected)
        if not chosen:
            break
        kept = _provable(source, current, chosen, findings, ignore, rejected)
        current = apply_edits(current, {edit for finding in kept for edit in finding.edits})
        applied.extend(kept)
    return FixResult(
        source=source,
        before=text,
        after=bom + current,
        applied=tuple(applied),
        remaining=scan_content(current, source=source, ignore=ignore),
    )


__all__ = ["FixResult", "apply_edits", "fix_content"]
