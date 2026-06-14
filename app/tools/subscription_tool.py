from __future__ import annotations
"""
Subscription tool — query and manage customer subscriptions.

Typed inputs/outputs with automatic logging via @tool_logged.
"""

from pydantic import BaseModel, Field

from app.db.connection import get_session
from app.db import repository
from app.observability.logger import tool_logged


# ── Typed I/O Models ─────────────────────────────────────────────────────────

class SubscriptionInfo(BaseModel):
    id: int
    customer_id: int
    plan: str
    status: str
    start_date: str
    end_date: str | None = None


class CancelResult(BaseModel):
    success: bool
    message: str


class UpgradeResult(BaseModel):
    success: bool
    message: str
    new_plan: str | None = None


# ── Tool Functions ───────────────────────────────────────────────────────────

@tool_logged("get_subscription")
async def get_subscription(
    conversation_id: str,
    customer_id: int,
) -> SubscriptionInfo | None:
    """Get the active subscription for a customer."""
    async with get_session() as session:
        sub = await repository.get_customer_subscription(session, customer_id)
        if not sub:
            return None
        return SubscriptionInfo(
            id=sub.id,
            customer_id=sub.customer_id,
            plan=sub.plan,
            status=sub.status,
            start_date=sub.start_date.isoformat(),
            end_date=sub.end_date.isoformat() if sub.end_date else None,
        )


@tool_logged("cancel_subscription")
async def cancel_subscription(
    conversation_id: str,
    customer_id: int,
) -> CancelResult:
    """Cancel a customer's active subscription."""
    async with get_session() as session:
        sub = await repository.cancel_subscription(session, customer_id)
        if not sub:
            return CancelResult(success=False, message="No active subscription found.")
        return CancelResult(
            success=True,
            message=f"Subscription {sub.id} (plan: {sub.plan}) has been cancelled.",
        )


@tool_logged("upgrade_subscription")
async def upgrade_subscription(
    conversation_id: str,
    customer_id: int,
    new_plan: str,
) -> UpgradeResult:
    """Upgrade a customer's subscription to a new plan."""
    valid_plans = {"basic", "standard", "premium"}
    if new_plan not in valid_plans:
        return UpgradeResult(
            success=False,
            message=f"Invalid plan '{new_plan}'. Valid plans: {', '.join(valid_plans)}",
        )

    async with get_session() as session:
        sub = await repository.upgrade_subscription(session, customer_id, new_plan)
        if not sub:
            return UpgradeResult(
                success=False, message="No active subscription found."
            )
        return UpgradeResult(
            success=True,
            message=f"Subscription upgraded to {new_plan}.",
            new_plan=new_plan,
        )


# ── OpenAI Function Schemas ─────────────────────────────────────────────────

SUBSCRIPTION_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_subscription",
            "description": "Get the current active subscription details for a customer.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer", "description": "The customer ID"},
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_subscription",
            "description": "Cancel a customer's active subscription.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer", "description": "The customer ID"},
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "upgrade_subscription",
            "description": "Upgrade a customer's subscription to a new plan (basic, standard, or premium).",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer", "description": "The customer ID"},
                    "new_plan": {
                        "type": "string",
                        "enum": ["basic", "standard", "premium"],
                        "description": "The new subscription plan",
                    },
                },
                "required": ["customer_id", "new_plan"],
            },
        },
    },
]
