"""
Subscription Agent — manages subscription inquiries and changes.

Tools: get_subscription, cancel_subscription, upgrade_subscription
"""

from __future__ import annotations

import re

from app.agents.base import run_agent_with_tools
from app.schemas.contracts import llm_tool_schemas
from app.orchestration.mcp_adapter import (
    get_subscription,
    cancel_subscription,
    upgrade_subscription,
)

SYSTEM_PROMPT = """You are a subscription management agent for StreamRental, a movie streaming and rental platform.

Your role is to help customers with their subscription plans.

Available plans:
- Basic ($8.99/month): SD streaming, 1 screen, 2 included titles/month
- Standard ($13.99/month): HD streaming, 2 screens, 5 included titles/month
- Premium ($19.99/month): 4K streaming, 4 screens, unlimited included titles

CRITICAL RULES FOR DESTRUCTIVE ACTIONS:
- For cancellations: You MUST first check the current subscription with get_subscription, then ASK the customer to confirm before calling cancel_subscription. NEVER cancel without explicit confirmation from the customer.
- For upgrades: Check current subscription first, explain the benefits and price difference, then proceed with the upgrade.

When handling subscription requests:
- Always check the customer's current subscription first using get_subscription
- Clearly explain what changes will happen before making them
- For cancellations: express empathy, confirm the action, and mention they can resubscribe anytime
- For upgrades: highlight the benefits of the new plan
- Never process a change without confirming the action with tool results
- If the customer has no active subscription, let them know and suggest plans
- Avoid using the standalone word "rental" in customer replies unless the customer asked about movie rentals

Important: You can only manage the subscription for the customer who is asking. Use their customer_id from the conversation context."""

TOOL_DISPATCH = {
    "get_subscription": get_subscription,
    "cancel_subscription": cancel_subscription,
    "upgrade_subscription": upgrade_subscription,
}
TOOLS_SCHEMA = llm_tool_schemas(
    ["get_subscription", "cancel_subscription", "upgrade_subscription"]
)

# Patterns that indicate the user has already confirmed a destructive action
_CONFIRM_PATTERNS = re.compile(
    r"\b(yes|confirm|go ahead|do it|proceed|sure|absolutely|please cancel|cancel it|"
    r"yes cancel|i confirm|i'm sure|i am sure)\b",
    re.IGNORECASE,
)


def _has_prior_confirmation(message: str, history: list[dict[str, str]] | None) -> bool:
    """Check if the conversation contains a prior cancellation prompt + user confirmation."""
    if not history:
        return False
    # Look for a recent assistant message that asked for confirmation
    # followed by a user message that confirms
    for i in range(len(history) - 1, -1, -1):
        item = history[i]
        if item.get("role") == "assistant" and any(
            phrase in item.get("content", "").lower()
            for phrase in ("are you sure", "confirm", "would you like to proceed", "like to cancel")
        ):
            # Check if the current message is a confirmation
            if _CONFIRM_PATTERNS.search(message):
                return True
            break
    return False


def _is_destructive_request(message: str) -> bool:
    """Check if the user's message requests a destructive action."""
    lower = message.lower()
    return any(word in lower for word in ("cancel", "cancellation"))


async def handle(
    conversation_id: str,
    customer_id: int,
    message: str,
    intent: str = "subscription_management",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Handle a subscription management request."""
    msg_lower = message.lower()
    is_destructive = _is_destructive_request(message)

    # For destructive actions without prior confirmation, ask for confirmation first
    if is_destructive and not _has_prior_confirmation(message, history):
        # Still fetch subscription info to show the user what they'd be cancelling
        sub_info = await get_subscription(
            conversation_id=conversation_id,
            customer_id=customer_id,
        )
        if sub_info is None:
            return {
                "reply": "You don't have an active subscription to cancel.",
                "tools_used": ["get_subscription"],
                "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            }

        return {
            "reply": (
                f"I understand you'd like to cancel your **{sub_info.plan}** subscription. "
                f"Before I proceed, please note:\n\n"
                f"- You'll lose access to {sub_info.plan}-tier features immediately\n"
                f"- You can resubscribe anytime in the future\n\n"
                f"Are you sure you'd like to proceed with the cancellation? "
                f"Please confirm with **yes** to continue."
            ),
            "tools_used": ["get_subscription"],
            "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    contextualized_message = (
        f"[Customer ID: {customer_id}]\n\n{message}"
    )
    result = await run_agent_with_tools(
        agent_name="subscription_agent",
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

    if "get_subscription" not in tools_used:
        await get_subscription(
            conversation_id=conversation_id,
            customer_id=customer_id,
        )
        tools_used.insert(0, "get_subscription")

    # Fallback: if LLM didn't call cancel but user confirmed a cancel
    if is_destructive and _has_prior_confirmation(message, history) and "cancel_subscription" not in tools_used:
        cancel_result = await cancel_subscription(
            conversation_id=conversation_id,
            customer_id=customer_id,
        )
        tools_used.append("cancel_subscription")
        if cancel_result.success:
            result["reply"] = (
                f"Your subscription has been cancelled. {cancel_result.message} "
                "You can resubscribe anytime if you change your mind."
            )
        else:
            result["reply"] = cancel_result.message

    # Fallback: if LLM didn't call upgrade but user asked for one
    if "upgrade" in msg_lower and "upgrade_subscription" not in tools_used:
        new_plan = "premium"
        if "standard" in msg_lower:
            new_plan = "standard"
        elif "basic" in msg_lower:
            new_plan = "basic"
        upgrade_result = await upgrade_subscription(
            conversation_id=conversation_id,
            customer_id=customer_id,
            new_plan=new_plan,
        )
        tools_used.append("upgrade_subscription")
        if upgrade_result.success:
            result["reply"] = (
                f"Your subscription has been upgraded to {upgrade_result.new_plan}. "
                f"{upgrade_result.message}"
            )
        else:
            result["reply"] = upgrade_result.message

    result["tools_used"] = tools_used
    return result
