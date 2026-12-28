"""Judging probe answers. Sending them for real is covered in tests/sdk."""

import pytest

from subnetready.domain.probe import CASES, Statuses, Verdict, judge


def verdicts(
    status_of: dict[str, int | None], default: int, replay: Statuses = (200, 401)
) -> dict[str, Verdict]:
    answers = [
        (case, replay if case.id == "replay" else (status_of.get(case.id, default),))
        for case in CASES
    ]
    return {result.case.id: result.verdict for result in judge(answers)}


GOOD: dict[str, int | None] = {"signed": 200, "whitespace": 200, "encoded-query": 200}


def test_a_secure_server_passes_everything() -> None:
    assert set(verdicts(GOOD, 401).values()) == {Verdict.PASS}


def test_a_server_that_accepts_a_replay_fails() -> None:
    assert verdicts(GOOD, 401, replay=(200, 200))["replay"] is Verdict.FAIL


def test_refusing_everyone_proves_nothing() -> None:
    result = verdicts({}, 403, replay=(403, 403))
    assert result["signed"] is Verdict.FAIL
    assert result["replay"] is Verdict.UNKNOWN


def test_crashes_fail_and_silence_is_unknown() -> None:
    result = verdicts({**GOOD, "nonce": 500, "stale": None}, 401)
    assert result["nonce"] is Verdict.FAIL
    assert result["stale"] is Verdict.UNKNOWN


def test_a_wrong_body_is_the_callers_mistake() -> None:
    assert verdicts({"signed": 422}, 401)["signed"] is Verdict.UNKNOWN


@pytest.mark.parametrize(
    ("statuses", "verdict"),
    [
        ((200, 401), Verdict.PASS),
        ((401, 200), Verdict.PASS),
        ((401, 401), Verdict.UNKNOWN),
        ((200, None), Verdict.UNKNOWN),
        ((200, 503), Verdict.FAIL),
    ],
)
def test_a_replay_passes_only_when_exactly_one_copy_got_through(
    statuses: Statuses, verdict: Verdict
) -> None:
    assert verdicts(GOOD, 401, replay=statuses)["replay"] is verdict


@pytest.mark.parametrize("status", [307, 429])
def test_redirects_and_rate_limits_prove_nothing(status: int) -> None:
    result = verdicts({**GOOD, "unsigned": status, "whitespace": status}, 401)
    assert result["unsigned"] is result["whitespace"] is Verdict.UNKNOWN
    assert verdicts({"signed": status}, 401)["body"] is Verdict.UNKNOWN
