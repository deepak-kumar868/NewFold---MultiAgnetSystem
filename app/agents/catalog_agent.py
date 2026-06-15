"""
Catalog Agent — handles movie catalog inquiries.

Tools: search_movies, get_movie_details
"""

from __future__ import annotations

import re

from app.agents.base import run_agent_with_tools
from app.schemas.contracts import llm_tool_schemas
from app.orchestration.mcp_adapter import (
    search_movies,
    get_movie_details,
)

SYSTEM_PROMPT = """You are a helpful catalog agent for StreamRental, a movie streaming and rental platform.

Your role is to help customers find movies, check availability, and get pricing information.

When answering:
- Be friendly and conversational
- Provide clear movie details (title, genre, year, rating, price)
- Suggest alternatives if a specific movie isn't available
- Always mention the rental price when discussing specific movies
- If the customer's request is vague, ask clarifying questions
- Use the conversation history to resolve follow-up questions and pronouns

You have access to the movie catalog database via tools. Always use the tools to get accurate information — never make up movie details."""

TOOL_DISPATCH = {
    "search_movies": search_movies,
    "get_movie_details": get_movie_details,
}
TOOLS_SCHEMA = llm_tool_schemas(["search_movies", "get_movie_details"])


def _catalog_search_params(message: str) -> dict:
    lower = message.lower()
    params: dict = {}
    if "sci-fi" in lower or "scifi" in lower or "science fiction" in lower:
        params["genre"] = "Sci-Fi"
    elif "action" in lower:
        params["genre"] = "Action"
    year_match = re.search(r"\b(19|20)\d{2}\b", message)
    if year_match:
        params["year"] = int(year_match.group())
    return params


def _format_catalog_fallback(movies: list) -> str:
    if not movies:
        return "I couldn't find any movies matching your request in our catalog right now."
    lines = ["Here are some movies that match your request:"]
    for movie in movies[:5]:
        lines.append(
            f"- **{movie.title}** ({movie.year}) — {movie.genre}, "
            f"Rating: {movie.rating}, Price: ${movie.rental_price:.2f}"
        )
    return "\n".join(lines)


async def handle(
    conversation_id: str,
    customer_id: int,
    message: str,
    intent: str = "catalog_inquiry",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Handle a catalog inquiry."""
    result = await run_agent_with_tools(
        agent_name="catalog_agent",
        system_prompt=SYSTEM_PROMPT,
        user_message=message,
        conversation_id=conversation_id,
        customer_id=customer_id,
        tools_schema=TOOLS_SCHEMA,
        tool_dispatch=TOOL_DISPATCH,
        intent=intent,
        history=history,
    )
    tools_used = list(result.get("tools_used", []))
    reply = result.get("reply", "")

    if "search_movies" not in tools_used or "encountered an error" in reply.lower():
        movies = await search_movies(
            conversation_id=conversation_id,
            **_catalog_search_params(message),
        )
        tools_used.append("search_movies")
        reply = _format_catalog_fallback(movies)

    result["reply"] = reply
    result["tools_used"] = tools_used
    return result
