from __future__ import annotations
"""
Input/output validation layer.

Wraps the guardrail agent's checks into a simple API used by the orchestrator.
"""

from app.agents.guardrail_agent import validate_input, validate_output


BLOCKED_INPUT_RESPONSE = (
    "I'm sorry, but I'm unable to process that request. "
    "If you need help, please rephrase your question or ask to speak with a human agent."
)

BLOCKED_OUTPUT_RESPONSE = (
    "I apologize, but I encountered an issue generating a safe response. "
    "Let me connect you with a human agent who can help."
)


async def check_input(conversation_id: str, message: str) -> dict:
    """
    Validate user input. Returns:
        {"safe": bool, "reason": str, "blocked_response": str | None, "token_usage": dict}
    """
    result = await validate_input(conversation_id, message)
    return {
        "safe": result["safe"],
        "reason": result.get("reason", ""),
        "blocked_response": None if result["safe"] else BLOCKED_INPUT_RESPONSE,
        "token_usage": result.get("token_usage", {}),
    }


async def check_output(
    conversation_id: str,
    response_text: str,
    tools_used: list[str] | None = None,
) -> dict:
    """
    Validate agent output. Returns:
        {"safe": bool, "reason": str, "sanitized_response": str | None, "token_usage": dict}
    """
    result = await validate_output(conversation_id, response_text, tools_used=tools_used)
    return {
        "safe": result["safe"],
        "reason": result.get("reason", ""),
        "sanitized_response": None if result["safe"] else BLOCKED_OUTPUT_RESPONSE,
        "token_usage": result.get("token_usage", {}),
    }
