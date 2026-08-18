"""x402 paid POST with a hard price cap, on the official Python x402 client.

The flow mirrors the ecosystem's payment plugin: probe the endpoint, parse the
402, and only then sign. The cap check happens BETWEEN parse and sign, so a
server quoting more than the configured ceiling is refused, never paid. The
board quotes the same terms to everyone (its 402 is also what its public
catalog crawlers index), but a client that signs whatever it is quoted has no
business holding a key.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import httpx

HTTP_TIMEOUT = 60.0
USDC_DECIMALS = 6


def _quoted_base_amount_usd(body: bytes) -> Decimal | None:
    """The base-network quote (USD) out of a v1 402 body, or None."""
    try:
        challenge = json.loads(body.decode("utf-8", "ignore"))
        for accept in challenge.get("accepts", []):
            if accept.get("network") == "base":
                atomic = Decimal(str(accept.get("maxAmountRequired")))
                return atomic / (Decimal(10) ** USDC_DECIMALS)
    except Exception:
        return None
    return None


def pay_and_post(
    url: str, payload: dict[str, Any], private_key: str, cap_usd: Decimal
) -> dict[str, Any]:
    try:
        from eth_account import Account
        from x402 import x402ClientSync
        from x402.http.x402_http_client import x402HTTPClientSync
        from x402.mechanisms.evm.exact import register_exact_evm_client
    except Exception as e:  # pragma: no cover - environment-dependent
        return {
            "status": "error",
            "message": f"x402 client unavailable ({e}); install hermes-bounty-board with its dependencies",
        }

    body = json.dumps(payload)
    headers = {"content-type": "application/json", "user-agent": "hermes-bounty-board/0.1"}

    with httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        probe = client.post(url, content=body, headers=headers)
    if probe.status_code == 200:
        return {"status": "success", **probe.json()}
    if probe.status_code != 402:
        return {"status": "error", "message": f"expected 402, got {probe.status_code}"}

    quoted = _quoted_base_amount_usd(probe.content)
    if quoted is None:
        return {"status": "error", "message": "402 carried no base-network USDC quote; refusing to sign"}
    if quoted > cap_usd:
        return {
            "status": "error",
            "message": f"quoted ${quoted} exceeds the ${cap_usd} cap; refusing to sign",
        }

    key = private_key if private_key.startswith("0x") else f"0x{private_key}"
    wallet = Account.from_key(key)
    x402_client = x402ClientSync()
    register_exact_evm_client(x402_client, wallet, networks="base")
    http_client = x402HTTPClientSync(x402_client)

    payment_headers, _ = http_client.handle_402_response(dict(probe.headers), probe.content)
    merged = dict(headers)
    merged.update(payment_headers)
    with httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        paid = client.post(url, content=body, headers=merged)
    if paid.status_code != 200:
        return {
            "status": "error",
            "message": f"paid call failed ({paid.status_code}): {paid.text[:200]}",
        }
    out = paid.json()
    if isinstance(out, dict):
        return {"status": "success", "paid_usd": str(quoted), **out}
    return {"status": "success", "paid_usd": str(quoted), "result": out}
