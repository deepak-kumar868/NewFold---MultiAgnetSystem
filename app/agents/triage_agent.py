"""
Triage Agent — classifies user intent and routes to specialist agents.

Uses Hugging Face chat completion to return a deterministic intent label.
No tools — pure classification.
"""

from __future__ import annotations

import json
import re
import time

from app.llm.hf_client import _strip_json_fence, generate_text
from app.observability.logger import estimate_cost, log_agent_call

SYSTEM_PROMPT = """You are a triage agent for a streaming and movie rental platform's customer support.

Your ONLY job is to classify the user's message into exactly one intent category and return structured JSON.

Intent categories:
- "greeting" — simple greetings, hellos, or conversational openers with no specific question
- "catalog_inquiry" — questions about movies, searching the catalog, availability, pricing, recommendations
- "subscription_management" — questions about subscription plans, upgrading, downgrading, cancelling subscriptions
- "rental_history" — questions about past rentals, rental details, rental receipts, return status
- "general_knowledge" — general platform questions (password reset, streaming quality, refund policy, device limits, etc.)
- "human_handoff" — requests to speak to a human, complaints, issues you cannot classify, abusive language

Respond ONLY with a JSON object in this exact format:
{"intent": "<one of the categories above>", "confidence": <float 0-1>, "reasoning": "<brief explanation>"}

Use the conversation history when the latest message is a follow-up (e.g. "what about that one?", "tell me more").

Do NOT include any other text outside the JSON."""


def _contains_term(text: str, term: str) -> bool:
    return re.search(rf"\b{re.escape(term)}s?\b", text, re.IGNORECASE) is not None


def _keyword_classify(message: str) -> dict | None:
    """Fast-path intent classification for common support requests."""
    lower = message.lower().strip()

    # Detect simple greetings (with optional punctuation)
    greeting_words = (
        "hello", "hi", "hey", "howdy", "hola", "good morning",
        "good afternoon", "good evening", "greetings", "sup",
        "what's up", "yo",
    )
    stripped = re.sub(r"[^\w\s']", "", lower).strip()
    if stripped in greeting_words or lower in greeting_words:
        return {
            "intent": "greeting",
            "confidence": 0.99,
            "reasoning": "Keyword match: simple greeting",
        }

    if any(
        phrase in lower
        for phrase in (
            "real person",
            "human agent",
            "speak with",
            "talk to a",
            "customer service",
        )
    ):
        return {
            "intent": "human_handoff",
            "confidence": 0.95,
            "reasoning": "Keyword match: human handoff request",
        }

    if "subscription" in lower or (
        "plan" in lower and any(word in lower for word in ("upgrade", "cancel", "premium", "basic"))
    ):
        return {
            "intent": "subscription_management",
            "confidence": 0.95,
            "reasoning": "Keyword match: subscription management",
        }

    if any(
        _contains_term(lower, term)
        for term in ("password", "refund", "device", "policy")
    ) or "reset my" in lower or "streaming quality" in lower:
        return {
            "intent": "general_knowledge",
            "confidence": 0.95,
            "reasoning": "Keyword match: general knowledge",
        }

    if _contains_term(lower, "rental") or _contains_term(lower, "rented"):
        return {
            "intent": "rental_history",
            "confidence": 0.95,
            "reasoning": "Keyword match: rental history",
        }

    if any(
        phrase in lower
        for phrase in (
            "movie",
            "movies",
            "sci-fi",
            "action",
            "film",
            "catalog",
            "available",
        )
    ):
        return {
            "intent": "catalog_inquiry",
            "confidence": 0.95,
            "reasoning": "Keyword match: catalog inquiry",
        }

    return None


async def classify_intent(
    conversation_id: str,
    message: str,
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Classify a user message into an intent category."""
    start = time.perf_counter()
    error_msg = None
    result: dict = {
        "intent": "human_handoff",
        "confidence": 0.0,
        "reasoning": "Triage not completed.",
        "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }

    try:
        keyword_result = _keyword_classify(message)
        if keyword_result:
            keyword_result["token_usage"] = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }
            result = keyword_result
            return result

        raw, usage = await generate_text(
            system_prompt=SYSTEM_PROMPT,
            user_message=message,
            history=history,
            temperature=0.0,
            max_output_tokens=512,
        )
        parsed = json.loads(_strip_json_fence(raw))

        valid_intents = {
            "greeting",
            "catalog_inquiry",
            "subscription_management",
            "rental_history",
            "general_knowledge",
            "human_handoff",
        }
        if parsed.get("intent") not in valid_intents:
            parsed["intent"] = "human_handoff"
            parsed["confidence"] = 0.5
            parsed["reasoning"] = "Could not classify — defaulting to human handoff."

        parsed["token_usage"] = usage
        result = parsed
        return result

    except (json.JSONDecodeError, KeyError) as exc:
        error_msg = f"Failed to parse triage response: {exc}"
        result = {
            "intent": "human_handoff",
            "confidence": 0.0,
            "reasoning": f"Triage parsing failed: {exc}",
            "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }
        return result
    except Exception as exc:
        error_msg = str(exc)
        keyword_result = _keyword_classify(message)
        if keyword_result:
            keyword_result["token_usage"] = {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            }
            result = keyword_result
            return result
        result = {
            "intent": "human_handoff",
            "confidence": 0.0,
            "reasoning": f"Triage error: {exc}",
            "token_usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }
        return result
    finally:
        usage_data = result.get("token_usage", {})
        latency_ms = (time.perf_counter() - start) * 1000
        log_agent_call(
            conversation_id=conversation_id,
            agent_name="triage_agent",
            intent=result.get("intent", "unknown"),
            latency_ms=latency_ms,
            prompt_tokens=usage_data.get("prompt_tokens", 0),
            completion_tokens=usage_data.get("completion_tokens", 0),
            total_tokens=usage_data.get("total_tokens", 0),
            estimated_cost_usd=estimate_cost(
                usage_data.get("prompt_tokens", 0),
                usage_data.get("completion_tokens", 0),
            ),
            error=error_msg,
        )
