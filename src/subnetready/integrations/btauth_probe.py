"""Send signed and deliberately broken requests to a miner.

Signatures come from the real SDK (``bt.http_auth.sign``), imported only when a
probe runs; install it with the ``live`` extra. The probe talks HTTP to the URL
it is given. It never contacts a chain and never signs a transaction.
"""

import http.client
import re
import secrets
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

from subnetready.domain.probe import CASES, ProbeCase, Statuses

_FIVE_MINUTES = 300 * 1_000_000_000


class ProbeSetupError(RuntimeError):
    """The probe cannot start: no SDK, no usable key, or a bad address or URL."""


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
        raise ProbeSetupError(msg) from error
    return bittensor


def load_signer(wallet: str | None, hotkey: str, dev_uri: str | None = None) -> Any:
    """Return the named wallet, a development key, or a fresh throwaway keypair."""
    bt = load_sdk()
    from bittensor.keyfiles import Keypair

    try:
        if wallet:
            named = bt.Wallet(name=wallet, hotkey=hotkey)
            _ = named.hotkey  # Read the key now rather than on the first request.
            return named
        return Keypair.create_from_uri(dev_uri or f"//subnetready-probe-{secrets.token_hex(16)}")
    except (OSError, ValueError, bt.BittensorError) as error:
        msg = f"cannot load the signing key: {error}"
        raise ProbeSetupError(msg) from error


def check_target(target: Target) -> None:
    """Raise :class:`ProbeSetupError` when no request could reach the target."""
    load_sdk()
    from bittensor.keyfiles import Keypair

    try:
        parts = urlsplit(target.url)
        reachable = parts.scheme in {"http", "https"} and parts.hostname and parts.port != 0
    except ValueError:
        reachable = False
    if not reachable or not target.url.isascii() or re.search(r"[\s\x00-\x1f]", target.url):
        msg = "the URL must look like http://host:port/path, percent-encoded"
        raise ProbeSetupError(msg)
    try:
        Keypair(ss58_address=target.receiver)
    except ValueError as error:
        msg = f"--receiver is not an SS58 address: {error}"
        raise ProbeSetupError(msg) from error


def _requests(target: Target, signer: Any) -> Iterator[tuple[ProbeCase, list[_Request]]]:
    """Build each case just before it is sent; its requests go out together.

    A signature is only good for seconds. One made ahead of time would expire
    while a slow miner answers earlier cases, and would then be refused for its
    age, which hides whether the attack itself was noticed.
    """
    from bittensor.keyfiles import Keypair

    auth = load_sdk().http_auth
    parts = urlsplit(target.url)
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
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

    def changed_body() -> _Request:
        request = signed()
        request.body += b" "
        return request

    def changed_target() -> _Request:
        request = signed()
        request.target += f"{joiner}injected=1"
        return request

    build: dict[str, Callable[[], _Request]] = {
        "signed": signed,
        "whitespace": lambda: signed(body=b"  " + target.body + b"\n "),
        "encoded-query": lambda: signed(f"{path}{joiner}probe=a%20b%2Fc"),
        "unsigned": lambda: _Request(path, target.body),
        "body": changed_body,
        "target": changed_target,
        "receiver": lambda: signed(receiver_ss58=stranger),
        "unbound": lambda: signed(receiver_ss58=None),
        "stale": lambda: signed(nonce_ns=time.time_ns() - _FIVE_MINUTES),
        "future": lambda: signed(nonce_ns=time.time_ns() + _FIVE_MINUTES),
        "sender": lambda: altered(**{auth.HEADER_HOTKEY: stranger}),
        "scheme": lambda: altered(**{auth.HEADER_CRYPTO: "ed25519"}),
        "nonce": lambda: altered(**{auth.HEADER_NONCE: "not-a-number"}),
        "replay": signed,
    }
    for case in CASES:
        request = build[case.id]()
        yield case, [request, request] if case.id == "replay" else [request]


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


def probe(target: Target, signer: Any) -> list[tuple[ProbeCase, Statuses]]:
    """Send every case and return its status codes, in order.

    The two copies of the replay case are sent at once. Waiting for the first
    answer would let the second expire on a miner that takes seconds to reply.
    """
    with ThreadPoolExecutor(max_workers=2) as pool:
        return [
            (case, tuple(pool.map(lambda request: _send(target, request), requests)))
            for case, requests in _requests(target, signer)
        ]


__all__ = ["ProbeSetupError", "Target", "check_target", "load_signer", "probe"]
