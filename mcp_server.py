"""
MCP Server — Model Context Protocol server for the support tools.

Exposes all platform tools via MCP so that Claude Desktop or other
MCP-compatible clients can use them directly.

Usage:
    python mcp_server.py                  # stdio transport (for Claude Desktop)
    mcp dev mcp_server.py                 # run with MCP Inspector for debugging
"""

import os
import sys
from typing import Any

from dotenv import load_dotenv

load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from mcp.server.fastmcp import FastMCP

# Initialize MCP server
mcp = FastMCP("pagila-support-mcp")


def _json_result(value: Any) -> str:
    """Serialize tool results for MCP clients."""
    import json

    if hasattr(value, "model_dump"):
        return value.model_dump_json()
    if isinstance(value, list):
        return json.dumps([
            item.model_dump() if hasattr(item, "model_dump") else item for item in value
        ])
    return json.dumps(value)


# ── Catalog Tools ────────────────────────────────────────────────────────────

@mcp.tool()
async def search_movies(
    conversation_id: str = "mcp-session",
    query: str = "",
    genre: str = "",
    year: int = 0,
) -> str:
    """Search the StreamRental movie catalog by title keyword, genre, or release year.

    Args:
        query: Title keyword to search for (optional)
        genre: Genre filter like Action, Sci-Fi, Drama (optional)
        year: Release year filter (optional, 0 means no filter)
    """
    from app.tools.catalog_tool import search_movies as _search

    results = await _search(
        conversation_id=conversation_id,
        query=query or None,
        genre=genre or None,
        year=year if year > 0 else None,
    )
    return _json_result(results)


@mcp.tool()
async def get_movie_details(movie_id: int, conversation_id: str = "mcp-session") -> str:
    """Get detailed information about a specific movie by its ID.

    Args:
        movie_id: The movie ID to look up
    """
    from app.tools.catalog_tool import get_movie_details as _get

    movie = await _get(conversation_id=conversation_id, movie_id=movie_id)
    return _json_result(movie)


# ── Subscription Tools ──────────────────────────────────────────────────────

@mcp.tool()
async def get_subscription(customer_id: int, conversation_id: str = "mcp-session") -> str:
    """Get the active subscription details for a customer.

    Args:
        customer_id: The customer ID to look up
    """
    from app.tools.subscription_tool import get_subscription as _get

    sub = await _get(conversation_id=conversation_id, customer_id=customer_id)
    return _json_result(sub)


@mcp.tool()
async def cancel_subscription(customer_id: int, conversation_id: str = "mcp-session") -> str:
    """Cancel a customer's active subscription.

    Args:
        customer_id: The customer ID whose subscription to cancel
    """
    from app.tools.subscription_tool import cancel_subscription as _cancel

    result = await _cancel(conversation_id=conversation_id, customer_id=customer_id)
    return _json_result(result)


@mcp.tool()
async def upgrade_subscription(
    customer_id: int,
    new_plan: str,
    conversation_id: str = "mcp-session",
) -> str:
    """Upgrade a customer's subscription to a new plan.

    Args:
        customer_id: The customer ID to upgrade
        new_plan: The new plan (basic, standard, or premium)
    """
    from app.tools.subscription_tool import upgrade_subscription as _upgrade

    result = await _upgrade(
        conversation_id=conversation_id, customer_id=customer_id, new_plan=new_plan
    )
    return _json_result(result)


# ── Rental Tools ─────────────────────────────────────────────────────────────

@mcp.tool()
async def get_rental_history(
    customer_id: int,
    limit: int = 10,
    conversation_id: str = "mcp-session",
) -> str:
    """Get the rental history for a customer.

    Args:
        customer_id: The customer ID to look up
        limit: Maximum number of rentals to return (default 10)
    """
    from app.tools.rental_tool import get_rental_history as _get

    rentals = await _get(
        conversation_id=conversation_id, customer_id=customer_id, limit=limit
    )
    return _json_result(rentals)


@mcp.tool()
async def get_rental_details(
    rental_id: int,
    conversation_id: str = "mcp-session",
) -> str:
    """Get detailed information about a specific rental transaction.

    Args:
        rental_id: The rental transaction ID to look up
        conversation_id: Conversation ID for tool-call logging
    """
    from app.tools.rental_tool import get_rental_details as _get

    rental = await _get(conversation_id=conversation_id, rental_id=rental_id)
    return _json_result(rental)


# ── Knowledge Base Tools ─────────────────────────────────────────────────────

@mcp.tool()
async def search_knowledge_base(
    query: str,
    top_k: int = 3,
    conversation_id: str = "mcp-session",
) -> str:
    """Search the support knowledge base for articles answering common questions.

    Args:
        query: The search query (e.g. 'password reset', 'refund policy')
    """
    from app.tools.kb_tool import search_knowledge_base as _search

    results = await _search(conversation_id=conversation_id, query=query, top_k=top_k)
    return _json_result(results)


# ── Handoff Tools ────────────────────────────────────────────────────────────

@mcp.tool()
async def create_handoff_ticket(
    customer_id: int,
    summary: str,
    reason: str = "",
    conversation_id: str = "mcp-session",
) -> str:
    """Escalate to a human support agent by creating a support ticket.

    Args:
        customer_id: The customer ID requesting help
        summary: Brief summary of the issue
        reason: Reason for escalation (optional)
    """
    from app.tools.handoff_tool import create_handoff_ticket as _create

    result = await _create(
        conversation_id=conversation_id,
        customer_id=customer_id,
        summary=summary,
        reason=reason,
    )
    return _json_result(result)


# ── MCP Resources ───────────────────────────────────────────────────────────

@mcp.resource("support://plans")
def get_plans() -> str:
    """Get available subscription plans and pricing."""
    return """
StreamRental Subscription Plans:

1. Basic - $8.99/month
   - SD streaming, 1 screen, 2 rentals/month

2. Standard - $13.99/month
   - HD streaming, 2 screens, 5 rentals/month

3. Premium - $19.99/month
   - 4K streaming, 4 screens, unlimited rentals
"""


@mcp.resource("support://tool-contracts")
def get_tool_contracts() -> str:
    """Get MCP-ready metadata for every exposed support tool."""
    import json

    from app.schemas.contracts import tool_contracts_json

    return json.dumps(
        {
            "server_name": "pagila-support-mcp",
            "tools": tool_contracts_json(),
        },
        indent=2,
    )


if __name__ == "__main__":
    # Initialize database before starting MCP server
    import asyncio
    from app.db.connection import init_db, get_session
    from app.db.repository import seed_data

    async def setup():
        await init_db()
        async with get_session() as session:
            await seed_data(session)

    asyncio.run(setup())

    # Run MCP server (stdio transport)
    mcp.run()
