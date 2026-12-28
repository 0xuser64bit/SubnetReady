"""What a correctly secured ``btauth/1`` endpoint does with hostile requests.

Pure definitions: which requests to send and how to judge each answer. Signing
and HTTP live in ``integrations/btauth_probe.py``.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

# One status per request of a case; ``None`` when no answer came.
Statuses = tuple[int | None, ...]


class Verdict(str, Enum):
    """The judgement on one probe."""

    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ProbeCase:
    """One request and the answer a secure server gives."""

    id: str
    title: str
    accepted: bool
    advice: str


CASES: tuple[ProbeCase, ...] = (
    ProbeCase(
        "signed",
        "A correctly signed request is accepted",
        True,
        "Trust this sender on the server, or pass --wallet for a hotkey it already admits.",
    ),
    ProbeCase(
        "whitespace",
        "Unusual JSON spacing still verifies",
        True,
        "Hash the raw received bytes, not re-serialized JSON.",
    ),
    ProbeCase(
        "encoded-query",
        "A percent-encoded query still verifies",
        True,
        "Rebuild the target from ASGI raw_path and query_string, not the decoded path.",
    ),
    ProbeCase("unsigned", "No headers", False, "Call bt.http_auth.verify before any work."),
    ProbeCase("body", "Body changed after signing", False, "Verify over the raw body bytes."),
    ProbeCase("target", "Query added after signing", False, "Pass the full target to verify."),
    ProbeCase(
        "receiver",
        "Signed for another miner",
        False,
        "Pass your own hotkey as self_hotkey_ss58.",
    ),
    ProbeCase("unbound", "No receiver named", False, "Keep require_receiver=True."),
    ProbeCase("stale", "Signed five minutes ago", False, "Keep max_age small (default 10 s)."),
    ProbeCase("future", "Dated five minutes ahead", False, "Keep allowed_skew small."),
    ProbeCase(
        "sender",
        "Claims another hotkey",
        False,
        "Use the hotkey returned by verify, never the header alone.",
    ),
    ProbeCase(
        "scheme",
        "Claims another signature scheme",
        False,
        "Take the scheme from your registry, not X-Bittensor-Crypto.",
    ),
    ProbeCase("nonce", "Nonce is not a number", False, "Map AuthError to 401."),
    ProbeCase(
        "replay",
        "The same request sent twice",
        False,
        "Share one NonceStore between all requests and workers.",
    ),
)


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """How the server answered one case."""

    case: ProbeCase
    status: int | None
    verdict: Verdict
    note: str = ""

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable mapping."""
        return {
            "id": self.case.id,
            "title": self.case.title,
            "expected": "accepted" if self.case.accepted else "rejected",
            "status": self.status,
            "verdict": self.verdict.value,
            "note": self.note,
        }


def _inconclusive(status: int | None) -> str | None:
    """Explain an answer that says nothing about the signature check."""
    if status is None:
        return "no answer"
    if 300 <= status < 400:
        return "redirected: probe the final URL"
    if status == 429:
        return "rate limited: raise the limit for this sender and try again"
    return None


def judge(answers: Iterable[tuple[ProbeCase, Statuses]]) -> tuple[ProbeResult, ...]:
    """Judge every answer.

    A server that refuses everyone also refuses attackers, which proves nothing.
    So rejections only count once the plain signed request got through. A replay
    is one request sent twice: exactly one copy must get through.
    """
    answers = tuple(answers)
    baseline = any(
        case.id == "signed" and all(map(_accepted, statuses)) for case, statuses in answers
    )
    return tuple(_judge(case, statuses, baseline=baseline) for case, statuses in answers)


def _accepted(status: int | None) -> bool:
    return status is not None and status < 300


def _judge(case: ProbeCase, statuses: Statuses, *, baseline: bool) -> ProbeResult:
    first, status = min(statuses, key=_order), max(statuses, key=_order)
    for answer in (first, status):
        if answer is not None and answer >= 500:
            note = "the server crashed instead of answering"
            return ProbeResult(case, answer, Verdict.FAIL, note)
        if reason := _inconclusive(answer):
            return ProbeResult(case, answer, Verdict.UNKNOWN, reason)
    if case.accepted:
        if status in {400, 404, 405, 415, 422}:
            return ProbeResult(case, status, Verdict.UNKNOWN, "check --body and the URL path")
        if not _accepted(status):
            verdict = Verdict.FAIL if case.id == "signed" or baseline else Verdict.UNKNOWN
            return ProbeResult(case, status, verdict, case.advice)
        verdict = Verdict.PASS if case.id == "signed" or baseline else Verdict.UNKNOWN
        return ProbeResult(case, status, verdict)
    if _accepted(status):
        return ProbeResult(case, status, Verdict.FAIL, case.advice)
    if not baseline:
        note = "proves nothing: the valid request was refused too"
        return ProbeResult(case, status, Verdict.UNKNOWN, note)
    if len(statuses) > 1 and not _accepted(first):
        note = "proves nothing: neither copy was accepted"
        return ProbeResult(case, status, Verdict.UNKNOWN, note)
    return ProbeResult(case, status, Verdict.PASS)


def _order(status: int | None) -> int:
    """Sort accepted answers first, whichever copy of a request they belong to."""
    return -1 if status is None else status


__all__ = ["CASES", "ProbeCase", "ProbeResult", "Statuses", "Verdict", "judge"]
