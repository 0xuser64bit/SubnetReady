"""A v11 miner whose signature checks look right and are not."""

import json

import bittensor as bt
from fastapi import FastAPI, Request

app = FastAPI()
wallet = bt.Wallet(name="miner", hotkey="default")


@app.post("/generate")
async def generate(request: Request) -> dict[str, str]:
    payload = await request.json()
    caller = bt.http_auth.verify(
        request.headers,
        json.dumps(payload).encode(),
        method="POST",
        path=request.url.path,
        self_hotkey_ss58=wallet.hotkey.ss58_address,
        expected_crypto_type=bt.parse_crypto_type(request.headers["X-Bittensor-Crypto"]),
    )
    return {"hello": caller.hotkey_ss58}
