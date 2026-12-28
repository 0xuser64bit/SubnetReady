"""Behavior tests for the btauth/1 payload inspector and official vectors."""

from dataclasses import replace

import pytest

from subnetready.domain.auth import (
    AuthInput,
    body_hash,
    build_payload,
    check_shape,
    get_golden_vector,
    golden_request,
    matches_golden,
)

EXPECTED_GOLDEN_PAYLOAD = """btauth/1
sr25519
POST
/generate?stream=false
341c57448e531310fbbe83f44cea2a5e838bd9e8a6b82b269f01d0dbbc23c3cc
1752076800000000000
5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY
5FHneW46xGXgs5mUiveU4sbTyGBzmstUspZC92UhjJM694ty"""


def test_golden_body_hash_matches_official_vector() -> None:
    request = golden_request("sr25519")
    assert body_hash(request.body) == get_golden_vector()["body_sha256"]


def test_golden_payload_is_exact_bytes() -> None:
    request = golden_request("sr25519")
    assert build_payload(request).decode("utf-8") == EXPECTED_GOLDEN_PAYLOAD


def test_payload_has_no_trailing_newline() -> None:
    assert not build_payload(golden_request("ed25519")).endswith(b"\n")


def test_golden_request_matches_golden() -> None:
    assert matches_golden(golden_request("sr25519"))
    assert matches_golden(golden_request("ed25519"))


def test_ed25519_golden_uses_ed25519_sender_scheme() -> None:
    payload = build_payload(golden_request("ed25519")).decode("utf-8").splitlines()
    assert payload[1] == "ed25519"
    assert payload[6] == get_golden_vector()["sender_ed25519"]


def test_method_is_uppercased_in_payload() -> None:
    golden = get_golden_vector()
    lower = AuthInput(
        method="post",
        target=str(golden["target"]),
        body=str(golden["body"]).encode("utf-8"),
        nonce=str(golden["nonce"]),
        sender=str(golden["sender_sr25519"]),
        receiver=str(golden["receiver"]),
    )
    assert build_payload(lower).splitlines()[2] == b"POST"


def test_unbound_receiver_uses_dash() -> None:
    request = AuthInput(
        method="GET",
        target="/health",
        body=b"",
        nonce="1",
        sender="5F...",
        receiver=None,
    )
    assert build_payload(request).splitlines()[-1] == b"-"
    assert check_shape(request).valid


def test_shape_rejects_bad_nonce() -> None:
    request = AuthInput(
        method="GET",
        target="/health",
        body=b"",
        nonce="123.45",
        sender="5F...",
    )
    result = check_shape(request)
    assert not result.valid
    assert any(issue.field == "nonce" for issue in result.issues)


def test_shape_rejects_unknown_scheme() -> None:
    request = AuthInput(
        method="GET",
        target="/health",
        body=b"",
        nonce="1",
        sender="5F...",
        scheme="rsa",
    )
    assert any(issue.field == "scheme" for issue in check_shape(request).issues)


def test_shape_rejects_decoded_target() -> None:
    request = AuthInput(
        method="GET",
        target="/a b?q=1",
        body=b"",
        nonce="1",
        sender="5F...",
    )
    assert any(issue.field == "target" for issue in check_shape(request).issues)


@pytest.mark.parametrize(
    ("field", "request_"),
    [
        ("method", replace(golden_request("sr25519"), method="A\nB")),
        ("sender", replace(golden_request("sr25519"), sender="A\nB")),
        ("receiver", replace(golden_request("sr25519"), receiver="A\nB")),
    ],
)
def test_shape_rejects_a_line_break_that_would_shift_the_payload(
    field: str, request_: AuthInput
) -> None:
    assert [issue.field for issue in check_shape(request_).issues] == [field]


def test_shape_result_serializes() -> None:
    result = check_shape(golden_request("sr25519"))
    payload = result.as_dict()
    assert payload["valid"] is True
    assert payload["body_sha256"] == get_golden_vector()["body_sha256"]
    rendered = payload["payload"]
    assert isinstance(rendered, str)
    assert rendered.startswith("btauth/1\n")
