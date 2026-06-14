from __future__ import annotations
"""
Structured logging and observability helpers.

Provides:
    - Configured structlog logger with JSON output
    - log_tool_call() — logs every tool invocation with conversation_id,
      tool_name, status, latency_ms, and error details
    - log_agent_call() — logs agent invocations with intent and token usage
    - tool_logging_decorator — wraps any tool function with automatic logging
"""

import functools
import time
from typing import Any, Callable

import structlog

# ── Configure structlog ──────────────────────────────────────────────────────

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(0),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)


def get_logger(name: str = __name__) -> structlog.BoundLogger:
    """Get a named structured logger."""
    return structlog.get_logger(name)


logger = get_logger("support_assistant")


# ── Tool Call Logging ────────────────────────────────────────────────────────

def log_tool_call(
    conversation_id: str,
    tool_name: str,
    status: str,
    latency_ms: float,
    error: str | None = None,
    **extra: Any,
) -> None:
    """Log a tool call with required observability fields."""
    log = get_logger("tool_call")
    log.info(
        "tool_call",
        conversation_id=conversation_id,
        tool_name=tool_name,
        status=status,
        latency_ms=round(latency_ms, 2),
        error=error,
        **extra,
    )


def log_agent_call(
    conversation_id: str,
    agent_name: str,
    intent: str,
    latency_ms: float,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    total_tokens: int = 0,
    estimated_cost_usd: float = 0.0,
    error: str | None = None,
) -> None:
    """Log an agent invocation with token usage and cost."""
    log = get_logger("agent_call")
    log.info(
        "agent_call",
        conversation_id=conversation_id,
        agent_name=agent_name,
        intent=intent,
        latency_ms=round(latency_ms, 2),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=round(estimated_cost_usd, 6),
        error=error,
    )


# ── Tool Logging Decorator ──────────────────────────────────────────────────

def tool_logged(tool_name: str) -> Callable:
    """
    Decorator that wraps an async tool function with automatic logging.

    The decorated function must accept `conversation_id` as its first argument.
    Logs status ("success" or "error"), latency, and error details.
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(conversation_id: str, *args: Any, **kwargs: Any) -> Any:
            start = time.perf_counter()
            try:
                result = await func(conversation_id, *args, **kwargs)
                latency_ms = (time.perf_counter() - start) * 1000
                log_tool_call(
                    conversation_id=conversation_id,
                    tool_name=tool_name,
                    status="success",
                    latency_ms=latency_ms,
                )
                return result
            except Exception as exc:
                latency_ms = (time.perf_counter() - start) * 1000
                log_tool_call(
                    conversation_id=conversation_id,
                    tool_name=tool_name,
                    status="error",
                    latency_ms=latency_ms,
                    error=str(exc),
                )
                raise

        return wrapper

    return decorator


# ── Cost Estimation ──────────────────────────────────────────────────────────

# GPT-5.4-mini pricing (per 1M tokens)
INPUT_COST_PER_M = 0.75
OUTPUT_COST_PER_M = 4.50


def estimate_cost(prompt_tokens: int, completion_tokens: int) -> float:
    """Estimate USD cost from token counts using GPT-5.4-mini pricing."""
    input_cost = (prompt_tokens / 1_000_000) * INPUT_COST_PER_M
    output_cost = (completion_tokens / 1_000_000) * OUTPUT_COST_PER_M
    return input_cost + output_cost
