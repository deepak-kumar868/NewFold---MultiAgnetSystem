from __future__ import annotations
"""MCP client adapter used by agents to call support tools.

The agent runtime imports this module instead of dispatching directly to the
database tool functions. Each call starts the local MCP server over stdio,
invokes one tool, and parses the JSON result back into the typed model expected
by the existing agent fallbacks.
"""

import json
import sys
from pathlib import Path
from typing import Any

from app.tools.catalog_tool import MovieDetail, MovieResult
from app.tools.handoff_tool import TicketResult
from app.tools.kb_tool import KBArticle
from app.tools.rental_tool import RentalDetail, RentalRecord
from app.tools.subscription_tool import CancelResult, SubscriptionInfo, UpgradeResult


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MCP_SERVER_PATH = PROJECT_ROOT / "mcp_server.py"


async def _call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> Any:
    """Call a tool on the local pagila-support-mcp server and decode JSON."""
    try:
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
    except ImportError as exc:
        raise RuntimeError(
            "MCP client package is not installed. Run `pip install -r requirements.txt` "
            "with Python 3.10+ before using MCP-backed tool dispatch."
        ) from exc

    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(MCP_SERVER_PATH)],
        cwd=str(PROJECT_ROOT),
    )
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)

    if not result.content:
        return None

    text = getattr(result.content[0], "text", "")
    return json.loads(text) if text else None


async def search_movies(
    conversation_id: str,
    query: str | None = None,
    genre: str | None = None,
    year: int | None = None,
) -> list[MovieResult]:
    data = await _call_mcp_tool(
        "search_movies",
        {
            "conversation_id": conversation_id,
            "query": query or "",
            "genre": genre or "",
            "year": year or 0,
        },
    )
    return [MovieResult(**item) for item in (data or [])]


async def get_movie_details(conversation_id: str, movie_id: int) -> MovieDetail | None:
    data = await _call_mcp_tool(
        "get_movie_details",
        {"conversation_id": conversation_id, "movie_id": movie_id},
    )
    return MovieDetail(**data) if data else None


async def get_subscription(
    conversation_id: str,
    customer_id: int,
) -> SubscriptionInfo | None:
    data = await _call_mcp_tool(
        "get_subscription",
        {"conversation_id": conversation_id, "customer_id": customer_id},
    )
    return SubscriptionInfo(**data) if data else None


async def cancel_subscription(
    conversation_id: str,
    customer_id: int,
) -> CancelResult:
    data = await _call_mcp_tool(
        "cancel_subscription",
        {"conversation_id": conversation_id, "customer_id": customer_id},
    )
    return CancelResult(**data)


async def upgrade_subscription(
    conversation_id: str,
    customer_id: int,
    new_plan: str,
) -> UpgradeResult:
    data = await _call_mcp_tool(
        "upgrade_subscription",
        {
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "new_plan": new_plan,
        },
    )
    return UpgradeResult(**data)


async def get_rental_history(
    conversation_id: str,
    customer_id: int,
    limit: int = 10,
) -> list[RentalRecord]:
    data = await _call_mcp_tool(
        "get_rental_history",
        {
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "limit": limit,
        },
    )
    return [RentalRecord(**item) for item in (data or [])]


async def get_rental_details(
    conversation_id: str,
    rental_id: int,
) -> RentalDetail | None:
    data = await _call_mcp_tool(
        "get_rental_details",
        {"conversation_id": conversation_id, "rental_id": rental_id},
    )
    return RentalDetail(**data) if data else None


async def search_knowledge_base(
    conversation_id: str,
    query: str,
    top_k: int = 3,
) -> list[KBArticle]:
    data = await _call_mcp_tool(
        "search_knowledge_base",
        {"conversation_id": conversation_id, "query": query, "top_k": top_k},
    )
    return [KBArticle(**item) for item in (data or [])]


async def create_handoff_ticket(
    conversation_id: str,
    customer_id: int,
    summary: str,
    reason: str = "",
) -> TicketResult:
    data = await _call_mcp_tool(
        "create_handoff_ticket",
        {
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "summary": summary,
            "reason": reason,
        },
    )
    return TicketResult(**data)
