"""Probe real servers over real HTTP with real signatures."""

import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

bt = pytest.importorskip("bittensor")

from bittensor.keyfiles import Keypair  # noqa: E402

from subnetready.domain.probe import Verdict, judge  # noqa: E402
from subnetready.integrations.btauth_probe import (  # noqa: E402
    ProbeSetupError,
    Target,
    check_target,
    load_signer,
    probe,
)

MINER = Keypair.create_from_uri("//Miner")
CALLER = Keypair.create_from_uri("//Caller")
Check = Callable[[BaseHTTPRequestHandler, bytes], None]


@contextmanager
def server(check: Check) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers.get("content-length", 0)))
            try:
                check(self, body)
                status = 200
            except bt.http_auth.AuthError:
                status = 401
            self.send_response(status)
            self.send_header("content-length", "0")
            self.end_headers()

        def log_message(self, *_: object) -> None: ...

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{http.server_port}/generate"
    finally:
        http.shutdown()
        http.server_close()


def failures(check: Check, query: str = "") -> set[str]:
    with server(check) as url:
        target = Target(url=url + query, receiver=MINER.ss58_address, body=b'{"a": 1}')
        results = judge(probe(target, CALLER))
    return {result.case.id for result in results if result.verdict is not Verdict.PASS}


def verify(request: BaseHTTPRequestHandler, body: bytes, **options: object) -> None:
    options.setdefault("nonce_store", STORE)
    options.setdefault("path", request.path)
    bt.http_auth.verify(
        request.headers,
        body,
        method="POST",
        self_hotkey_ss58=MINER.ss58_address,
        expected_crypto_type=bt.CRYPTO_SR25519,
        **options,
    )


STORE = bt.http_auth.InMemoryNonceStore()


def test_a_correct_server_passes_all_checks() -> None:
    assert failures(verify) == set()


@pytest.mark.parametrize(
    ("check", "caught"),
    [
        (lambda request, body: None, {"unsigned", "body", "replay", "stale"}),
        (lambda r, b: verify(r, b, require_receiver=False), {"unbound"}),
        (lambda r, b: verify(r, b, max_age=3600), {"stale"}),
        (
            lambda r, b: verify(r, b, nonce_store=bt.http_auth.InMemoryNonceStore()),
            {"replay"},
        ),
        (lambda r, b: verify(r, b.strip()), {"whitespace"}),
        (lambda r, b: verify(r, b, path=r.path.split("?")[0]), {"encoded-query", "target"}),
    ],
    ids=["no auth", "unbound allowed", "long window", "store per call", "re-encoded", "path only"],
)
def test_each_mistake_is_caught(check: Check, caught: set[str]) -> None:
    assert caught <= failures(check)


def test_a_slow_miner_does_not_hide_a_missing_check() -> None:
    """Signatures must not expire while the miner works on earlier cases."""

    def slow(request: BaseHTTPRequestHandler, body: bytes) -> None:
        # A one second window stands in for the default ten.
        store = bt.http_auth.InMemoryNonceStore()
        verify(request, body, max_age=1.0, nonce_store=store, require_receiver=False)
        time.sleep(0.6)

    assert failures(slow) == {"replay", "unbound"}


def test_the_query_of_the_url_is_sent() -> None:
    paths: list[str] = []

    def check(request: BaseHTTPRequestHandler, body: bytes) -> None:
        paths.append(request.path)
        verify(request, body)

    assert failures(check, "?model=a%2Fb") == set()
    assert all(path.startswith("/generate?model=a%2Fb") for path in paths)


@pytest.mark.parametrize(
    "url", ["http://h:port/", "http:///x", "ftp://h/", "h/x", "http://h/a b", "http://h/é"]
)
def test_an_unusable_url_is_refused(url: str) -> None:
    with pytest.raises(ProbeSetupError, match="URL"):
        check_target(Target(url=url, receiver=MINER.ss58_address, body=b""))


def test_unusable_keys_and_addresses_are_refused() -> None:
    with pytest.raises(ProbeSetupError, match="SS58"):
        check_target(Target(url="http://h/", receiver="nope", body=b""))
    with pytest.raises(ProbeSetupError, match="signing key"):
        load_signer(None, "default", "not-a-uri")
    with pytest.raises(ProbeSetupError, match="signing key"):
        load_signer("subnetready-no-such-wallet", "default")
