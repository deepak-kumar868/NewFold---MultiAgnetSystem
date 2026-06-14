"""
Handoff tool — escalate to a human support representative.

Creates a support ticket in the database for follow-up.
"""

from pydantic import BaseModel, Field

from app.db.connection import get_session
from app.db import repository
from app.observability.logger import tool_logged


# ── Typed I/O Models ─────────────────────────────────────────────────────────

class HandoffInput(BaseModel):
    customer_id: int = Field(..., description="Customer requesting handoff")
    conversation_id: str = Field(..., description="Current conversation ID")
    summary: str = Field(..., description="Summary of the issue for the human agent")
    reason: str = Field(default="", description="Reason for escalation")


class TicketResult(BaseModel):
    ticket_id: int
    status: str
    message: str


# ── Tool Functions ───────────────────────────────────────────────────────────

@tool_logged("create_handoff_ticket")
async def create_handoff_ticket(
    conversation_id: str,
    customer_id: int,
    summary: str,
    reason: str = "",
) -> TicketResult:
    """Create a support ticket to escalate to a human agent."""
    async with get_session() as session:
        ticket = await repository.create_support_ticket(
            session,
            customer_id=customer_id,
            conversation_id=conversation_id,
            summary=summary,
            reason=reason,
        )
        return TicketResult(
            ticket_id=ticket.id,
            status=ticket.status,
            message=(
                f"Support ticket #{ticket.id} has been created. "
                "A human agent will follow up with you shortly."
            ),
        )


# ── OpenAI Function Schemas ─────────────────────────────────────────────────

HANDOFF_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "create_handoff_ticket",
            "description": "Escalate the conversation to a human support agent by creating a support ticket.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer", "description": "The customer ID"},
                    "summary": {"type": "string", "description": "Brief summary of the issue"},
                    "reason": {"type": "string", "description": "Reason for escalation"},
                },
                "required": ["customer_id", "summary"],
            },
        },
    },
]
