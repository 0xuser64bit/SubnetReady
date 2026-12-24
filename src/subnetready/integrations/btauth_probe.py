"""Send signed and deliberately broken requests to a miner.

Signatures come from the real SDK (``bt.http_auth.sign``), imported only when a
probe runs; install it with the ``live`` extra. The probe talks HTTP to the URL
it is given. It never contacts a chain and never signs a transaction.
"""

import http.client
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from subnetready.domain.probe import CASES, ProbeCase

_FIVE_MINUTES = 300 * 1_000_000_000


class MissingSdkError(RuntimeError):
    """The optional bittensor dependency is not installed."""


@dataclass(frozen=True, slots=True)
class Target:
    """Where to send requests and who should receive them."""

    url: str
    receiver: str
    body: bytes
    timeout: float = 10.0


@dataclass(slots=True)
class _Request:
    target: str
    body: bytes
    headers: dict[str, str] = field(default_factory=dict)


def load_sdk() -> Any:
    """Import bittensor, or explain how to install it."""
    try:
        import bittensor
    except ImportError as error:
        msg = "probe signs with the real SDK; install it with: pip install 'subnetready[live]'"
        raise MissingSdkError(msg) from error
    return bittensor


def load_signer(wallet: str | None, hotkey: str, dev_uri: str | None = None) -> Any:
    """Return the named wallet, a development key, or a fresh throwaway keypair."""
    bt = load_sdk()
    if wallet:
        return bt.Wallet(name=wallet, hotkey=hotkey)
    from bittensor.keyfiles import Keypair

    return Keypair.create_from_uri(dev_uri or f"//subnetready-probe-{time.time_ns()}")


def _requests(target: Target, signer: Any) -> Iterator[tuple[ProbeCase, list[_Request]]]:
    """Build each case; the last request of a case is the one that is judged."""
    from bittensor.keyfiles import Keypair

    auth = load_sdk().http_auth
    path = urlsplit(target.url).path or "/"
    stranger = Keypair.create_from_uri("//subnetready-other").ss58_address
    joiner = "&" if "?" in path else "?"

    def signed(where: str = path, body: bytes = target.body, **options: Any) -> _Request:
        options.setdefault("receiver_ss58", target.receiver)
        headers = auth.sign(signer, method="POST", path=where, body=body, **options)
        return _Request(where, body, dict(headers))

    def altered(**headers: str) -> _Request:
        request = signed()
        request.headers.update(headers)
        return request

    replayed = signed()
    changed_body, changed_target = signed(), signed()
    changed_body.body += b" "
    changed_target.target += f"{joiner}injected=1"
    now = time.time_ns()
    built = {
        "signed": [signed()],
        "whitespace": [signed(body=b"  " + target.body + b"\n ")],
        "encoded-query": [signed(f"{path}{joiner}probe=a%20b%2Fc")],
        "unsigned": [_Request(path, target.body)],
        "body": [changed_body],
        "target": [changed_target],
        "receiver": [signed(receiver_ss58=stranger)],
        "unbound": [signed(receiver_ss58=None)],
        "stale": [signed(nonce_ns=now - _FIVE_MINUTES)],
        "future": [signed(nonce_ns=now + _FIVE_MINUTES)],
        "sender": [altered(**{auth.HEADER_HOTKEY: stranger})],
        "scheme": [altered(**{auth.HEADER_CRYPTO: "ed25519"})],
        "nonce": [altered(**{auth.HEADER_NONCE: "not-a-number"})],
        "replay": [replayed, replayed],
    }
    for case in CASES:
        yield case, built[case.id]


def _send(target: Target, request: _Request) -> int | None:
    parts = urlsplit(target.url)
    factory = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    connection = factory(parts.hostname or "", parts.port, timeout=target.timeout)
    try:
        headers = {"content-type": "application/json", **request.headers}
        connection.request("POST", request.target, body=request.body, headers=headers)
        return connection.getresponse().status
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def probe(target: Target, signer: Any) -> list[tuple[ProbeCase, int | None]]:
    """Send every case and return the status codes, in order."""
    answers: list[tuple[ProbeCase, int | None]] = []
    for case, requests in _requests(target, signer):
        status: int | None = None
        for request in requests:
            status = _send(target, request)
        answers.append((case, status))
    return answers


__all__ = ["MissingSdkError", "Target", "load_signer", "probe"]
