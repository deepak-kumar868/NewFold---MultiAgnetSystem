"""
Agent Router — the main orchestration layer.

Flow:
    1. Validate input via guardrails
    2. Classify intent via triage agent
    3. Route to specialist agent
    4. Validate output via guardrails
    5. Return structured response
"""

import time

from app.agents import triage_agent
from app.agents import catalog_agent
from app.agents import subscription_agent
from app.agents import rental_history_agent
from app.agents import knowledge_agent
from app.agents import human_handoff_agent
from app.guardrails.validator import check_input, check_output
from app.observability.logger import get_logger
from app.schemas.request import ChatRequest
from app.schemas.response import ChatResponse, TokenUsage

logger = get_logger("agent_router")

# Maps intent → agent module
AGENT_MAP = {
    "catalog_inquiry": catalog_agent,
    "subscription_management": subscription_agent,
    "rental_history": rental_history_agent,
    "general_knowledge": knowledge_agent,
    "human_handoff": human_handoff_agent,
}

LOW_CONFIDENCE_THRESHOLD = 0.6

GREETING_RESPONSE = (
    "Hello! 👋 Welcome to StreamRental support. "
    "I'm here to help you with movie rentals, subscriptions, account questions, and more. "
    "How can I assist you today?"
)


async def route_request(request: ChatRequest) -> ChatResponse:
    """
    Route a chat request through the full agent pipeline.

    Steps:
        1. Input guardrail check
        2. Intent classification (triage)
        3. Specialist agent dispatch
        4. Output guardrail check
        5. Return response with metadata
    """
    start = time.perf_counter()
    total_prompt_tokens = 0
    total_completion_tokens = 0
    tools_used: list[str] = []

    conversation_id = request.conversation_id
    customer_id = request.customer_id
    message = request.message
    history = [{"role": item.role, "content": item.content} for item in request.history]

    logger.info(
        "request_received",
        conversation_id=conversation_id,
        customer_id=customer_id,
        message_length=len(message),
        history_turns=len(history),
    )

    # ── Step 1: Input Guardrail ──────────────────────────────────────────
    input_check = await check_input(conversation_id, message)
    total_prompt_tokens, total_completion_tokens = _accumulate_tokens(
        input_check.get("token_usage", {}),
        total_prompt_tokens,
        total_completion_tokens,
    )

    if not input_check["safe"]:
        logger.warning(
            "input_blocked",
            conversation_id=conversation_id,
            reason=input_check["reason"],
        )
        return ChatResponse(
            conversation_id=conversation_id,
            intent="blocked",
            selected_agent="guardrail_agent",
            agent="guardrail_agent",
            answer=input_check["blocked_response"],
            reply=input_check["blocked_response"],
            confidence=1.0,
            tools_used=[],
            citations=[],
            next_action="revise_request_or_handoff",
            guardrail_result={
                "triggered": True,
                "safe": False,
                "stage": "input",
                "reason": input_check["reason"],
            },
            token_usage=_build_token_usage(total_prompt_tokens, total_completion_tokens),
            guardrail_triggered=True,
        )

    # ── Step 2: Triage / Intent Classification ───────────────────────────
    triage_result = await triage_agent.classify_intent(conversation_id, message, history)
    intent = triage_result["intent"]
    confidence = float(triage_result.get("confidence", 0.0))
    total_prompt_tokens, total_completion_tokens = _accumulate_tokens(
        triage_result.get("token_usage", {}),
        total_prompt_tokens,
        total_completion_tokens,
    )

    if intent != "human_handoff" and confidence < LOW_CONFIDENCE_THRESHOLD:
        logger.info(
            "low_confidence_handoff",
            conversation_id=conversation_id,
            original_intent=intent,
            confidence=confidence,
        )
        intent = "human_handoff"

    logger.info(
        "intent_classified",
        conversation_id=conversation_id,
        intent=intent,
        confidence=confidence,
    )

    # ── Step 3: Route to Specialist Agent ────────────────────────────────

    # Handle greetings directly — no specialist agent needed
    if intent == "greeting":
        total_latency_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "request_completed",
            conversation_id=conversation_id,
            agent="triage_agent",
            intent=intent,
            tools_used=[],
            latency_ms=round(total_latency_ms, 2),
            total_tokens=total_prompt_tokens + total_completion_tokens,
        )
        return ChatResponse(
            conversation_id=conversation_id,
            intent=intent,
            selected_agent="triage_agent",
            agent="triage_agent",
            answer=GREETING_RESPONSE,
            reply=GREETING_RESPONSE,
            confidence=confidence,
            tools_used=[],
            citations=[],
            next_action="none",
            guardrail_result={"triggered": False, "safe": True, "stage": "none", "reason": ""},
            token_usage=_build_token_usage(total_prompt_tokens, total_completion_tokens),
            guardrail_triggered=False,
        )

    agent_module = AGENT_MAP.get(intent, human_handoff_agent)
    selected_agent = agent_module.__name__.split(".")[-1]

    agent_result = await agent_module.handle(
        conversation_id=conversation_id,
        customer_id=customer_id,
        message=message,
        intent=intent,
        history=history,
    )

    reply = agent_result.get("reply", "")
    tools_used = agent_result.get("tools_used", [])
    citations = agent_result.get("citations", _citations_for_tools(tools_used))
    agent_token_usage = agent_result.get("token_usage", {})
    total_prompt_tokens += agent_token_usage.get("prompt_tokens", 0)
    total_completion_tokens += agent_token_usage.get("completion_tokens", 0)

    # ── Step 4: Output Guardrail ─────────────────────────────────────────
    output_check = await check_output(conversation_id, reply, tools_used=tools_used)
    total_prompt_tokens, total_completion_tokens = _accumulate_tokens(
        output_check.get("token_usage", {}),
        total_prompt_tokens,
        total_completion_tokens,
    )

    guardrail_triggered = False
    guardrail_result = {
        "triggered": False,
        "safe": True,
        "stage": "output",
        "reason": output_check.get("reason", ""),
    }
    if not output_check["safe"]:
        logger.warning(
            "output_blocked",
            conversation_id=conversation_id,
            reason=output_check["reason"],
        )
        reply = output_check["sanitized_response"]
        guardrail_triggered = True
        guardrail_result = {
            "triggered": True,
            "safe": False,
            "stage": "output",
            "reason": output_check["reason"],
        }

    # ── Step 5: Build Response ───────────────────────────────────────────
    total_latency_ms = (time.perf_counter() - start) * 1000
    logger.info(
        "request_completed",
        conversation_id=conversation_id,
        agent=selected_agent,
        intent=intent,
        tools_used=tools_used,
        latency_ms=round(total_latency_ms, 2),
        total_tokens=total_prompt_tokens + total_completion_tokens,
    )

    return ChatResponse(
        conversation_id=conversation_id,
        intent=intent,
        selected_agent=selected_agent,
        agent=selected_agent,
        answer=reply,
        reply=reply,
        confidence=confidence,
        tools_used=tools_used,
        citations=citations,
        next_action=_next_action(intent, guardrail_triggered),
        guardrail_result=guardrail_result,
        token_usage=_build_token_usage(total_prompt_tokens, total_completion_tokens),
        guardrail_triggered=guardrail_triggered,
    )


def _build_token_usage(prompt_tokens: int, completion_tokens: int) -> TokenUsage:
    """Build a TokenUsage model from accumulated counts."""
    from app.observability.logger import estimate_cost

    return TokenUsage(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=prompt_tokens + completion_tokens,
        estimated_cost_usd=round(estimate_cost(prompt_tokens, completion_tokens), 6),
    )


def _accumulate_tokens(
    token_usage: dict,
    prompt_tokens: int,
    completion_tokens: int,
) -> tuple[int, int]:
    """Accumulate token usage from a sub-step into the running totals."""
    if not token_usage:
        return prompt_tokens, completion_tokens
    return (
        prompt_tokens + token_usage.get("prompt_tokens", 0),
        completion_tokens + token_usage.get("completion_tokens", 0),
    )


def _citations_for_tools(tools_used: list[str]) -> list[str]:
    """Infer concise source labels from the tools used by the specialist."""
    source_by_tool = {
        "search_movies": "database:movies",
        "get_movie_details": "database:movies",
        "get_subscription": "database:subscriptions",
        "cancel_subscription": "database:subscriptions",
        "upgrade_subscription": "database:subscriptions",
        "get_rental_history": "database:rentals",
        "get_rental_details": "database:rentals",
        "search_knowledge_base": "kb/support_articles.md",
        "create_handoff_ticket": "database:support_tickets",
    }
    return list(dict.fromkeys(source_by_tool[tool] for tool in tools_used if tool in source_by_tool))


def _next_action(intent: str, guardrail_triggered: bool) -> str:
    """Return the reviewer-facing next action for the response contract."""
    if guardrail_triggered:
        return "human_review"
    if intent == "human_handoff":
        return "wait_for_human_agent"
    return "none"
