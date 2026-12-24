"""Judging probe answers. Sending them for real is covered in tests/sdk."""

from subnetready.domain.probe import CASES, Verdict, judge


def verdicts(status_of: dict[str, int | None], default: int) -> dict[str, Verdict]:
    answers = [(case, status_of.get(case.id, default)) for case in CASES]
    return {result.case.id: result.verdict for result in judge(answers)}


GOOD = {"signed": 200, "whitespace": 200, "encoded-query": 200}


def test_a_secure_server_passes_everything() -> None:
    assert set(verdicts(dict(GOOD), 401).values()) == {Verdict.PASS}


def test_a_server_that_accepts_a_replay_fails() -> None:
    assert verdicts({**GOOD, "replay": 200}, 401)["replay"] is Verdict.FAIL


def test_refusing_everyone_proves_nothing() -> None:
    result = verdicts({}, 403)
    assert result["signed"] is Verdict.FAIL
    assert result["replay"] is Verdict.UNKNOWN


def test_crashes_fail_and_silence_is_unknown() -> None:
    result = verdicts({**GOOD, "nonce": 500, "stale": None}, 401)
    assert result["nonce"] is Verdict.FAIL
    assert result["stale"] is Verdict.UNKNOWN


def test_a_wrong_body_is_the_callers_mistake() -> None:
    assert verdicts({"signed": 422}, 401)["signed"] is Verdict.UNKNOWN
