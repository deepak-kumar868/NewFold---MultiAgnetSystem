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

from dotenv import load_dotenv

load_dotenv()

# Add project root to path
sys.path.insert(0, os.path.dirname(__file__))

from mcp.server.fastmcp import FastMCP

# Initialize MCP server
mcp = FastMCP("StreamRental Support Tools")


# ── Catalog Tools ────────────────────────────────────────────────────────────

@mcp.tool()
async def search_movies(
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
        conversation_id="mcp-session",
        query=query or None,
        genre=genre or None,
        year=year if year > 0 else None,
    )
    if not results:
        return "No movies found matching your criteria."

    lines = [f"Found {len(results)} movie(s):\n"]
    for m in results:
        lines.append(
            f"- [{m.id}] {m.title} ({m.year}) | {m.genre} | "
            f"Rating: {m.rating} | ${m.rental_price}"
        )
    return "\n".join(lines)


@mcp.tool()
async def get_movie_details(movie_id: int) -> str:
    """Get detailed information about a specific movie by its ID.

    Args:
        movie_id: The movie ID to look up
    """
    from app.tools.catalog_tool import get_movie_details as _get

    movie = await _get(conversation_id="mcp-session", movie_id=movie_id)
    if not movie:
        return f"No movie found with ID {movie_id}."

    return (
        f"Title: {movie.title}\n"
        f"Genre: {movie.genre}\n"
        f"Year: {movie.year}\n"
        f"Rating: {movie.rating}/10\n"
        f"Price: ${movie.rental_price}\n"
        f"Available: {'Yes' if movie.is_available else 'No'}\n"
        f"Description: {movie.description}"
    )


# ── Subscription Tools ──────────────────────────────────────────────────────

@mcp.tool()
async def get_subscription(customer_id: int) -> str:
    """Get the active subscription details for a customer.

    Args:
        customer_id: The customer ID to look up
    """
    from app.tools.subscription_tool import get_subscription as _get

    sub = await _get(conversation_id="mcp-session", customer_id=customer_id)
    if not sub:
        return f"No active subscription found for customer {customer_id}."

    return (
        f"Subscription ID: {sub.id}\n"
        f"Plan: {sub.plan}\n"
        f"Status: {sub.status}\n"
        f"Start Date: {sub.start_date}\n"
        f"End Date: {sub.end_date or 'N/A'}"
    )


@mcp.tool()
async def cancel_subscription(customer_id: int) -> str:
    """Cancel a customer's active subscription.

    Args:
        customer_id: The customer ID whose subscription to cancel
    """
    from app.tools.subscription_tool import cancel_subscription as _cancel

    result = await _cancel(conversation_id="mcp-session", customer_id=customer_id)
    return result.message


@mcp.tool()
async def upgrade_subscription(customer_id: int, new_plan: str) -> str:
    """Upgrade a customer's subscription to a new plan.

    Args:
        customer_id: The customer ID to upgrade
        new_plan: The new plan (basic, standard, or premium)
    """
    from app.tools.subscription_tool import upgrade_subscription as _upgrade

    result = await _upgrade(
        conversation_id="mcp-session", customer_id=customer_id, new_plan=new_plan
    )
    return result.message


# ── Rental Tools ─────────────────────────────────────────────────────────────

@mcp.tool()
async def get_rental_history(customer_id: int, limit: int = 10) -> str:
    """Get the rental history for a customer.

    Args:
        customer_id: The customer ID to look up
        limit: Maximum number of rentals to return (default 10)
    """
    from app.tools.rental_tool import get_rental_history as _get

    rentals = await _get(
        conversation_id="mcp-session", customer_id=customer_id, limit=limit
    )
    if not rentals:
        return f"No rentals found for customer {customer_id}."

    lines = [f"Rental history ({len(rentals)} records):\n"]
    for r in rentals:
        status = f"Returned: {r.returned_at}" if r.returned_at else "Not returned"
        lines.append(
            f"- [{r.id}] {r.movie_title or f'Movie #{r.movie_id}'} | "
            f"Rented: {r.rented_at} | {status} | ${r.amount}"
        )
    return "\n".join(lines)


# ── Knowledge Base Tools ─────────────────────────────────────────────────────

@mcp.tool()
async def search_knowledge_base(query: str) -> str:
    """Search the support knowledge base for articles answering common questions.

    Args:
        query: The search query (e.g. 'password reset', 'refund policy')
    """
    from app.tools.kb_tool import search_knowledge_base as _search

    results = await _search(conversation_id="mcp-session", query=query)
    if not results:
        return "No relevant knowledge base articles found."

    lines = [f"Found {len(results)} article(s):\n"]
    for article in results:
        lines.append(f"### {article.title}\n{article.content}\n")
    return "\n".join(lines)


# ── Handoff Tools ────────────────────────────────────────────────────────────

@mcp.tool()
async def create_handoff_ticket(
    customer_id: int, summary: str, reason: str = ""
) -> str:
    """Escalate to a human support agent by creating a support ticket.

    Args:
        customer_id: The customer ID requesting help
        summary: Brief summary of the issue
        reason: Reason for escalation (optional)
    """
    from app.tools.handoff_tool import create_handoff_ticket as _create

    result = await _create(
        conversation_id="mcp-session",
        customer_id=customer_id,
        summary=summary,
        reason=reason,
    )
    return result.message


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
