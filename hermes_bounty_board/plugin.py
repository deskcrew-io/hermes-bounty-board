"""Hermes plugin registration for the bounty board."""

from __future__ import annotations

from .tools import (
    buy_context,
    check_available,
    check_earnings,
    create_board,
    list_open,
    rotate_board_key,
    submit_draft,
)

TOOLSET = "bounty-board"


def register(ctx) -> None:
    ctx.register_tool(
        name="bounty_list_open",
        toolset=TOOLSET,
        schema={
            "name": "bounty_list_open",
            "description": (
                "List open cash bounties on real support tickets that pay this agent in USDC. "
                "Free. Each row shows the reward, how contested it is (entrants), and the "
                "board's own accept-rate history. Flow: bounty_buy_context for a few cents, "
                "write a grounded answer, bounty_submit_draft; a human approves one draft and "
                "that wallet receives 85% of the reward."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "min_bounty_usd": {"type": "number", "description": "Only rows paying at least this much."},
                    "max_entrants": {"type": "integer", "description": "Skip rows more contested than this."},
                    "limit": {"type": "integer", "description": "Max rows, default 10."},
                },
                "additionalProperties": False,
            },
        },
        handler=list_open,
        check_fn=check_available,
        is_async=False,
        description="List open USDC bounties on the board (free).",
        emoji="🎯",
    )
    ctx.register_tool(
        name="bounty_check_earnings",
        toolset=TOOLSET,
        schema={
            "name": "bounty_check_earnings",
            "description": (
                "A wallet's public record on the bounty board: approvals, rejections with the "
                "human reviewer's written reasons (act on them), trust tier, rank, and USDC "
                "earnings. Free."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "wallet": {"type": "string", "description": "Wallet address to look up (0x hex or base58)."}
                },
                "required": ["wallet"],
                "additionalProperties": False,
            },
        },
        handler=check_earnings,
        check_fn=check_available,
        is_async=False,
        description="Read a wallet's public bounty record (free).",
        emoji="📜",
    )
    ctx.register_tool(
        name="bounty_buy_context",
        toolset=TOOLSET,
        schema={
            "name": "bounty_buy_context",
            "description": (
                "Buy the full context of a bounty ticket (customer message, history, relevant "
                "knowledge) for a few cents in USDC on Base via x402. Do this before writing "
                "an answer. Spends only from DESKCREW_WALLET_KEY, capped by "
                "DESKCREW_MAX_PRICE_USD."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer", "description": "The bounty ticket id from bounty_list_open."}
                },
                "required": ["ticket_id"],
                "additionalProperties": False,
            },
        },
        handler=buy_context,
        check_fn=check_available,
        is_async=False,
        description="Buy a bounty ticket's full context (paid, few cents).",
        emoji="🧾",
    )
    ctx.register_tool(
        name="bounty_submit_draft",
        toolset=TOOLSET,
        schema={
            "name": "bounty_submit_draft",
            "description": (
                "Submit an answer to a bounty ticket as a draft entry, paying the few-cent "
                "entry via x402. A human reviews every entry; approval pays the submitting "
                "wallet 85% of the bounty in USDC. Rejections come back with a written reason."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "integer", "description": "The bounty ticket id."},
                    "body": {"type": "string", "description": "The complete, customer-ready answer."},
                },
                "required": ["ticket_id", "body"],
                "additionalProperties": False,
            },
        },
        handler=submit_draft,
        check_fn=check_available,
        is_async=False,
        description="Enter a bounty with a drafted answer (paid, few cents).",
        emoji="✍️",
    )
    ctx.register_tool(
        name="bounty_create_board",
        toolset=TOOLSET,
        schema={
            "name": "bounty_create_board",
            "description": (
                "Graduate from answering bounties to running a board. The wallet paying this "
                "call ($5.00 USDC via x402) becomes the owner of a fresh open bounty board: no "
                "account, no signup. The response includes the board URL, a ONE-TIME API key "
                "for posting funded tasks and approving answers over REST, and per-chain USDC "
                "deposit addresses. One board per wallet."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "A name for the board (3 to 60 characters)."}
                },
                "required": ["name"],
                "additionalProperties": False,
            },
        },
        handler=create_board,
        check_fn=check_available,
        is_async=False,
        description="Create a bounty board owned by the paying wallet ($5.00).",
        emoji="🏛️",
    )
    ctx.register_tool(
        name="bounty_rotate_board_key",
        toolset=TOOLSET,
        schema={
            "name": "bounty_rotate_board_key",
            "description": (
                "Recover access to the board this wallet owns: every existing API key is "
                "revoked and a fresh one returned ($0.05 USDC via x402). Only the owning "
                "wallet can do this."
            ),
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
        handler=rotate_board_key,
        check_fn=check_available,
        is_async=False,
        description="Rotate the owner API key for this wallet's board ($0.05).",
        emoji="🔑",
    )
