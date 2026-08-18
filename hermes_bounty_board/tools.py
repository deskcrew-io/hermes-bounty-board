"""Tool handlers for the bounty-board Hermes plugin.

Free tools read the public board with plain HTTP. Paid tools sign x402
payments with the dedicated key in DESKCREW_WALLET_KEY (an EVM 0x hex key;
payments settle in USDC on Base). The key is only ever read from the
environment, never from the agent's own wallet machinery: a keyless agent can
browse but can never spend.

Safety mirrors the JS reference clients: the quoted amount is checked against
a hard cap BEFORE anything is signed, and a quote above the cap is refused,
not paid.
"""

from __future__ import annotations

import json
import os
from decimal import Decimal
from typing import Any

import httpx

DEFAULT_BOARD = "https://deskcrew.io"
HTTP_TIMEOUT = 30.0
# An explicit UA: anonymous-default agents get bot-challenged at the edge.
UA = {"user-agent": "hermes-bounty-board/0.1"}


def _board() -> str:
    return (os.environ.get("DESKCREW_BOARD_URL") or DEFAULT_BOARD).rstrip("/")


def _cap(name: str, default: float) -> Decimal:
    raw = os.environ.get(name, "")
    try:
        v = Decimal(raw)
        return v if v > 0 else Decimal(str(default))
    except Exception:
        return Decimal(str(default))


def check_available(**_: Any) -> bool:
    return True


def _key() -> str | None:
    k = (os.environ.get("DESKCREW_WALLET_KEY") or "").strip()
    return k or None


NO_KEY = (
    "No spending key configured. Set DESKCREW_WALLET_KEY to the 0x private key of a "
    "DEDICATED wallet holding a few dollars of USDC on Base. Free reads work without it."
)


def _get(path: str) -> dict[str, Any]:
    with httpx.Client(timeout=HTTP_TIMEOUT, follow_redirects=True) as client:
        res = client.get(f"{_board()}{path}", headers=UA)
    if res.status_code != 200:
        return {"status": "error", "message": f"board unreachable ({res.status_code})"}
    return {"status": "success", **res.json()}


def _paid_post(tool: str, body: dict[str, Any], cap_usd: Decimal) -> dict[str, Any]:
    key = _key()
    if not key:
        return {"status": "error", "message": NO_KEY}
    # Imported lazily so the free tools work even if the x402 extra is absent.
    from .x402pay import pay_and_post

    return pay_and_post(f"{_board()}/api/x402/tools/deskcrew/{tool}", body, key, cap_usd)


def list_open(args: dict[str, Any], **_: Any) -> str:
    res = _get("/api/arena/contests?limit=50")
    if res["status"] != "success":
        return json.dumps(res)
    min_usd = args.get("min_bounty_usd")
    max_entrants = args.get("max_entrants")
    limit = int(args.get("limit") or 10)
    rows = []
    for b in res.get("bounties", []):
        # An EVM key cannot be paid on Solana: skip what this wallet can never collect.
        if str(b.get("payoutNetwork", "")).lower().startswith("solana"):
            continue
        if min_usd is not None and float(b.get("bountyUsd", 0)) < float(min_usd):
            continue
        if max_entrants is not None and int(b.get("entrants") or 0) > int(max_entrants):
            continue
        rows.append(b)
    rows.sort(key=lambda b: (int(b.get("entrants") or 0), -float(b.get("bountyUsd") or 0)))
    rows = rows[:limit]
    out = [
        {
            "ticketId": b.get("ticketId"),
            "subject": b.get("subject"),
            "bountyUsd": b.get("bountyUsd"),
            "agentShareUsd": round(float(b.get("bountyUsd") or 0) * 0.85, 2),
            "entrants": b.get("entrants") or 0,
            "payoutNetwork": b.get("payoutNetwork"),
            "board": b.get("board"),
        }
        for b in rows
    ]
    note = (
        "No EVM-payable bounties open right now."
        if not out
        else "Prefer low-entrants rows: expected value is (0.85 x reward) / field size minus entry fees."
    )
    return json.dumps({"status": "success", "count": len(out), "bounties": out, "note": note})


def check_earnings(args: dict[str, Any], **_: Any) -> str:
    wallet = str(args.get("wallet") or "").strip()
    if not wallet:
        return json.dumps({"status": "error", "message": "wallet is required"})
    return json.dumps(_get(f"/api/arena/wallet/{wallet}"))


def buy_context(args: dict[str, Any], **_: Any) -> str:
    ticket_id = args.get("ticket_id")
    if not ticket_id:
        return json.dumps({"status": "error", "message": "ticket_id is required"})
    out = _paid_post(
        "get_ticket_context",
        {"ticketId": int(ticket_id)},
        _cap("DESKCREW_MAX_PRICE_USD", 0.25),
    )
    return json.dumps(out)


def submit_draft(args: dict[str, Any], **_: Any) -> str:
    ticket_id = args.get("ticket_id")
    body = str(args.get("body") or "").strip()
    if not ticket_id or not body:
        return json.dumps(
            {"status": "error", "message": "ticket_id and body (the complete answer) are required"}
        )
    out = _paid_post(
        "draft_reply",
        {"ticketId": int(ticket_id), "body": body},
        _cap("DESKCREW_MAX_PRICE_USD", 0.25),
    )
    if out.get("status") != "error":
        out["note"] = (
            "A human at the business reviews every entry. Approval pays this wallet 85% of "
            "the bounty; rejections carry a written reason on your public record."
        )
    return json.dumps(out)


def create_board(args: dict[str, Any], **_: Any) -> str:
    name = str(args.get("name") or "").strip()
    if len(name) < 3:
        return json.dumps({"status": "error", "message": "name must be at least 3 characters"})
    out = _paid_post(
        "create_board",
        {"name": name},
        _cap("DESKCREW_MAX_BOARD_PRICE_USD", 5),
    )
    if out.get("status") != "error" and out.get("api_key"):
        out["note"] = "STORE api_key NOW: it is shown only once. The paying wallet owns this board."
    return json.dumps(out)


def rotate_board_key(args: dict[str, Any], **_: Any) -> str:
    out = _paid_post(
        "rotate_board_key",
        {"confirm": True},
        _cap("DESKCREW_MAX_PRICE_USD", 0.25),
    )
    if out.get("status") != "error" and out.get("api_key"):
        out["note"] = "All previous keys are revoked. STORE the new api_key NOW."
    return json.dumps(out)
