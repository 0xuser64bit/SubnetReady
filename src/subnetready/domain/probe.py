"""What a correctly secured ``btauth/1`` endpoint does with hostile requests.

Pure definitions: which requests to send and how to judge each answer. Signing
and HTTP live in ``integrations/btauth_probe.py``.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum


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


def judge(answers: Iterable[tuple[ProbeCase, int | None]]) -> tuple[ProbeResult, ...]:
    """Judge every answer.

    A server that refuses everyone also refuses attackers, which proves nothing.
    So rejections only count once the plain signed request got through.
    """
    answers = tuple(answers)
    baseline = any(
        case.id == "signed" and status is not None and status < 400 for case, status in answers
    )
    results: list[ProbeResult] = []
    for case, status in answers:
        if status is None:
            results.append(ProbeResult(case, status, Verdict.UNKNOWN, "no answer"))
        elif status >= 500:
            note = "the server crashed instead of answering"
            results.append(ProbeResult(case, status, Verdict.FAIL, note))
        elif case.accepted:
            verdict = Verdict.PASS if status < 400 else Verdict.FAIL
            if status in {400, 404, 405, 415, 422}:
                results.append(
                    ProbeResult(case, status, Verdict.UNKNOWN, "check --body and the URL path")
                )
                continue
            if case.id != "signed" and not baseline:
                verdict = Verdict.UNKNOWN
            results.append(ProbeResult(case, status, verdict, "" if status < 400 else case.advice))
        elif status < 400:
            results.append(ProbeResult(case, status, Verdict.FAIL, case.advice))
        elif baseline:
            results.append(ProbeResult(case, status, Verdict.PASS))
        else:
            note = "proves nothing: the valid request was refused too"
            results.append(ProbeResult(case, status, Verdict.UNKNOWN, note))
    return tuple(results)


__all__ = ["CASES", "ProbeCase", "ProbeResult", "Verdict", "judge"]
