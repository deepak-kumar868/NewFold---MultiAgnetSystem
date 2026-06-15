"""
Rental History Agent — retrieves and explains past rental transactions.

Tools: get_rental_history, get_rental_details
"""

from __future__ import annotations

from app.agents.base import run_agent_with_tools
from app.schemas.contracts import llm_tool_schemas
from app.orchestration.mcp_adapter import (
    get_rental_history,
    get_rental_details,
)

SYSTEM_PROMPT = """You are a rental history agent for StreamRental, a movie streaming and rental platform.

Your role is to help customers review their past movie rentals.

When answering:
- Present rental information clearly (movie title, date rented, date returned, amount paid)
- Calculate total spending if asked
- Mention if a rental hasn't been returned yet
- Be helpful with identifying specific rentals if the customer is vague
- If the customer has no rentals, let them know and suggest browsing the catalog

Important: You can only view rental history for the customer who is asking. Use their customer_id from the conversation context."""

TOOL_DISPATCH = {
    "get_rental_history": get_rental_history,
    "get_rental_details": get_rental_details,
}
TOOLS_SCHEMA = llm_tool_schemas(["get_rental_history", "get_rental_details"])


async def handle(
    conversation_id: str,
    customer_id: int,
    message: str,
    intent: str = "rental_history",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Handle a rental history inquiry."""
    contextualized_message = (
        f"[Customer ID: {customer_id}]\n\n{message}"
    )
    result = await run_agent_with_tools(
        agent_name="rental_history_agent",
        system_prompt=SYSTEM_PROMPT,
        user_message=contextualized_message,
        conversation_id=conversation_id,
        customer_id=customer_id,
        tools_schema=TOOLS_SCHEMA,
        tool_dispatch=TOOL_DISPATCH,
        intent=intent,
        history=history,
    )
    tools_used = list(result.get("tools_used", []))
    reply = result.get("reply", "")

    if "get_rental_history" not in tools_used or "encountered an error" in reply.lower():
        rentals = await get_rental_history(
            conversation_id=conversation_id,
            customer_id=customer_id,
        )
        tools_used.append("get_rental_history")
        if not rentals:
            reply = "You don't have any rental history yet."
        else:
            total = sum(r.amount for r in rentals)
            lines = [f"Based on your rental history, you've spent ${total:.2f} on rentals."]
            for rental in rentals[:5]:
                lines.append(
                    f"- **{rental.movie_title}** — rented {rental.rented_at[:10]}, "
                    f"amount ${rental.amount:.2f}"
                )
            reply = "\n".join(lines)

    result["reply"] = reply
    result["tools_used"] = tools_used
    return result
