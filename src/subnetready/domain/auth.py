"""Pure ``btauth/1`` signed-request payload inspector.

This module builds the exact eight-line payload defined by the official Bittensor
v11 signed-request guide and checks request shape against the published golden
test vectors. It deliberately does **not** verify signatures: that requires the
real ``bt.http_auth.verify`` implementation and trusted sender keys. Nothing
here imports the SDK, reads wallets, or performs network I/O.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from importlib.resources import files

_CATALOG_PACKAGE = "subnetready.data"
_CATALOG_NAME = "auth-spec.json"
_VERSION_MARKER = "btauth/1"
_UNBOUND_RECEIVER = "-"
_NONCE_RE = re.compile(r"^[0-9]+$")
_SCHEME_RE = re.compile(r"^(?:sr25519|ed25519|hashed|hashed-ed25519)$")


@dataclass(frozen=True, slots=True)
class AuthInput:
    """The parts of an HTTP request covered by a ``btauth/1`` signature."""

    method: str
    target: str
    body: bytes
    nonce: str
    sender: str
    receiver: str | None = None
    scheme: str = "sr25519"


@dataclass(frozen=True, slots=True)
class ShapeIssue:
    """A single request-shape problem found by :func:`check_shape`."""

    field: str
    problem: str


@dataclass(frozen=True, slots=True)
class AuthShape:
    """Result of checking a request's ``btauth/1`` shape."""

    valid: bool
    issues: tuple[ShapeIssue, ...]
    body_sha256: str
    payload: bytes

    def as_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation of this shape result."""
        return {
            "valid": self.valid,
            "issues": [{"field": issue.field, "problem": issue.problem} for issue in self.issues],
            "body_sha256": self.body_sha256,
            "payload": self.payload.decode("utf-8"),
        }


def _load_spec() -> dict[str, object]:
    resource = files(_CATALOG_PACKAGE).joinpath(_CATALOG_NAME)
    payload: dict[str, object] = json.loads(resource.read_text(encoding="utf-8"))
    return payload


_SPEC = _load_spec()
_GOLDEN_RAW = _SPEC["golden_vectors"]
if not isinstance(_GOLDEN_RAW, dict):
    msg = "auth-spec.json: 'golden_vectors' must be an object"
    raise TypeError(msg)
_GOLDEN: dict[str, str] = {str(key): str(value) for key, value in _GOLDEN_RAW.items()}


def get_spec() -> dict[str, object]:
    """Return the checked btauth/1 specification catalog."""
    return _SPEC


def get_golden_vector() -> dict[str, object]:
    """Return the official golden test vector values."""
    return dict(_GOLDEN)


def body_hash(body: bytes) -> str:
    """Return lowercase SHA-256 hex of the raw body bytes."""
    return hashlib.sha256(body).hexdigest()


def build_payload(request: AuthInput) -> bytes:
    """Build the exact eight-line UTF-8 payload (no trailing newline)."""
    lines = (
        _VERSION_MARKER,
        request.scheme,
        request.method.upper(),
        request.target,
        body_hash(request.body),
        request.nonce,
        request.sender,
        request.receiver if request.receiver else _UNBOUND_RECEIVER,
    )
    return "\n".join(lines).encode("utf-8")


def check_shape(request: AuthInput) -> AuthShape:
    """Validate canonical ``btauth/1`` shape without verifying a signature."""
    issues: list[ShapeIssue] = []

    if not request.method or not request.method.isascii():
        issues.append(ShapeIssue("method", "method must be a non-empty ASCII string"))
    elif request.method != request.method.upper():
        issues.append(ShapeIssue("method", "method must be uppercase"))

    if not request.target.startswith("/"):
        issues.append(ShapeIssue("target", "request target must start with /"))
    if any(character.isspace() for character in request.target):
        issues.append(ShapeIssue("target", "request target must be percent-encoded, not decoded"))

    # The payload is separated by line breaks, so one inside a value would move the rest.
    for field, value in (
        ("method", request.method),
        ("sender", request.sender),
        ("receiver", request.receiver or ""),
    ):
        if any(character.isspace() for character in value):
            issues.append(ShapeIssue(field, f"{field} must not contain whitespace"))

    if not _NONCE_RE.fullmatch(request.nonce):
        issues.append(ShapeIssue("nonce", "nonce must be a decimal string kept as text"))
    if not request.sender:
        issues.append(ShapeIssue("sender", "sender SS58 is required"))
    if request.receiver is not None and not request.receiver:
        issues.append(
            ShapeIssue("receiver", "use None for an unbound request, not an empty string")
        )
    if not _SCHEME_RE.fullmatch(request.scheme):
        issues.append(ShapeIssue("scheme", "unknown crypto scheme"))

    payload = build_payload(request)
    if payload.endswith(b"\n"):
        issues.append(ShapeIssue("payload", "payload must not have a trailing newline"))

    return AuthShape(
        valid=not issues,
        issues=tuple(issues),
        body_sha256=body_hash(request.body),
        payload=payload,
    )


def golden_request(scheme: str) -> AuthInput:
    """Build an :class:`AuthInput` from the official golden test vector."""
    if scheme not in {"sr25519", "ed25519"}:
        msg = "golden vector supports sr25519 and ed25519 only"
        raise ValueError(msg)
    sender_key = "sender_sr25519" if scheme == "sr25519" else "sender_ed25519"
    return AuthInput(
        method=_GOLDEN["method"],
        target=_GOLDEN["target"],
        body=_GOLDEN["body"].encode("utf-8"),
        nonce=_GOLDEN["nonce"],
        sender=_GOLDEN[sender_key],
        receiver=_GOLDEN["receiver"],
        scheme=scheme,
    )


def matches_golden(request: AuthInput) -> bool:
    """Return whether the request reproduces the published golden payload/hash."""
    if request.scheme not in {"sr25519", "ed25519"}:
        return False  # Vectors are published for these two schemes only.
    expected = golden_request(request.scheme)
    return (
        build_payload(request) == build_payload(expected)
        and body_hash(request.body) == _GOLDEN["body_sha256"]
    )


__all__ = [
    "AuthInput",
    "AuthShape",
    "ShapeIssue",
    "body_hash",
    "build_payload",
    "check_shape",
    "get_golden_vector",
    "get_spec",
    "golden_request",
    "matches_golden",
]
