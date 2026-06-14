from __future__ import annotations
"""
Base agent utilities shared across all specialist agents.

Provides a reusable `run_agent_with_tools` function that handles:
- Hugging Face chat completion with prompt-based tool calling
- Tool dispatch loop (handles multiple rounds of tool calls)
- Token usage tracking and cost estimation
- Structured logging
"""

import time
from typing import Any, Callable, Awaitable

from app.llm.hf_client import run_with_tools
from app.observability.logger import estimate_cost, log_agent_call

# Maximum tool-call rounds to prevent infinite loops
MAX_TOOL_ROUNDS = 5


async def run_agent_with_tools(
    agent_name: str,
    system_prompt: str,
    user_message: str,
    conversation_id: str,
    customer_id: int,
    tools_schema: list[dict],
    tool_dispatch: dict[str, Callable[..., Awaitable[Any]]],
    intent: str = "",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """
    Run a specialist agent with Hugging Face chat + tool prompts.

    Returns:
        dict with: reply, tools_used, token_usage
    """
    start = time.perf_counter()
    error_msg = None
    tools_used: list[str] = []
    total_prompt_tokens = 0
    total_completion_tokens = 0
    reply = ""

    try:
        reply, tools_used, token_usage = await run_with_tools(
            system_prompt=system_prompt,
            user_message=user_message,
            history=history,
            tools_schema=tools_schema,
            tool_dispatch=tool_dispatch,
            conversation_id=conversation_id,
            customer_id=customer_id,
            get_param_names=_get_param_names,
        )
        total_prompt_tokens = token_usage["prompt_tokens"]
        total_completion_tokens = token_usage["completion_tokens"]

        return {
            "reply": reply,
            "tools_used": tools_used,
            "token_usage": {
                "prompt_tokens": total_prompt_tokens,
                "completion_tokens": total_completion_tokens,
                "total_tokens": total_prompt_tokens + total_completion_tokens,
                "estimated_cost_usd": estimate_cost(total_prompt_tokens, total_completion_tokens),
            },
        }

    except Exception as exc:
        error_msg = str(exc)
        return {
            "reply": (
                "I encountered an error processing your request. "
                "Please try again or ask to speak with a human agent."
            ),
            "tools_used": tools_used,
            "token_usage": {
                "prompt_tokens": total_prompt_tokens,
                "completion_tokens": total_completion_tokens,
                "total_tokens": total_prompt_tokens + total_completion_tokens,
                "estimated_cost_usd": 0.0,
            },
        }

    finally:
        latency_ms = (time.perf_counter() - start) * 1000
        log_agent_call(
            conversation_id=conversation_id,
            agent_name=agent_name,
            intent=intent,
            latency_ms=latency_ms,
            prompt_tokens=total_prompt_tokens,
            completion_tokens=total_completion_tokens,
            total_tokens=total_prompt_tokens + total_completion_tokens,
            estimated_cost_usd=estimate_cost(total_prompt_tokens, total_completion_tokens),
            error=error_msg,
        )


def _get_param_names(func: Callable) -> list[str]:
    """Get parameter names for a function (handles wrapped functions)."""
    import inspect

    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__
    try:
        sig = inspect.signature(func)
        return list(sig.parameters.keys())
    except (ValueError, TypeError):
        return []
