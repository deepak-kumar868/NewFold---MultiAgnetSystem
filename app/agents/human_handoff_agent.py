"""
Human Handoff Agent — escalates conversations to human support.

Tools: create_handoff_ticket
"""

from __future__ import annotations

from app.agents.base import run_agent_with_tools
from app.schemas.contracts import llm_tool_schemas
from app.orchestration.mcp_adapter import (
    create_handoff_ticket,
)

SYSTEM_PROMPT = """You are a human handoff agent for StreamRental, a movie streaming and rental platform.

Your role is to gracefully escalate conversations to a human support representative when:
- The customer explicitly asks to speak with a human
- The issue is too complex for automated support
- The customer is upset or frustrated
- The issue involves billing disputes or account security concerns

When escalating:
- Acknowledge the customer's concern empathetically
- Create a support ticket with a clear summary of the issue
- Provide the ticket number to the customer
- Let them know a human agent will follow up
- Thank them for their patience

Always use the create_handoff_ticket tool to formally escalate."""

TOOL_DISPATCH = {
    "create_handoff_ticket": create_handoff_ticket,
}
TOOLS_SCHEMA = llm_tool_schemas(["create_handoff_ticket"])


async def handle(
    conversation_id: str,
    customer_id: int,
    message: str,
    intent: str = "human_handoff",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Handle an escalation to human support."""
    contextualized_message = (
        f"[Customer ID: {customer_id}]\n\n{message}"
    )
    result = await run_agent_with_tools(
        agent_name="human_handoff_agent",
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
    if "create_handoff_ticket" not in tools_used:
        ticket = await create_handoff_ticket(
            conversation_id=conversation_id,
            customer_id=customer_id,
            summary=message,
        )
        tools_used.append("create_handoff_ticket")
        result["reply"] = (
            f"I understand your frustration and I'm here to help. "
            f"I've created support ticket #{ticket.ticket_id} for you. "
            f"A human agent will follow up shortly. Thank you for your patience."
        )

    result["tools_used"] = tools_used
    return result
