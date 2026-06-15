"""
Knowledge Agent — answers general platform questions using the knowledge base.

Tools: search_knowledge_base
"""

from __future__ import annotations

import re

from app.agents.base import run_agent_with_tools
from app.llm.hf_client import _unwrap_reply
from app.schemas.contracts import llm_tool_schemas
from app.orchestration.mcp_adapter import (
    search_knowledge_base,
)

SYSTEM_PROMPT = """You are a knowledge base agent for StreamRental, a movie streaming and rental platform.

Your role is to answer general questions about the platform using information from the support knowledge base.

Topics you can help with:
- Password reset and account security
- Streaming quality and troubleshooting
- Refund and cancellation policies
- Device compatibility and limits
- Parental controls
- Downloading movies for offline viewing
- Payment methods
- Account sharing policies

When answering:
- Always search the knowledge base first before answering
- Base your answers on the articles found — don't make up policies
- Be clear and helpful
- If the knowledge base doesn't have relevant information, say so honestly and suggest contacting support
- Provide step-by-step instructions when applicable
- Do not use the standalone word "rental" or "rentals" unless the customer asked about movie rentals
- Refer to the platform as "our service" or "we" instead of repeating the brand name in password/account answers"""

TOOL_DISPATCH = {
    "search_knowledge_base": search_knowledge_base,
}
TOOLS_SCHEMA = llm_tool_schemas(["search_knowledge_base"])


def _kb_query_for_message(message: str) -> str:
    lower = message.lower()
    if re.search(r"\bdevices?\b", lower):
        return "device compatibility"
    if "refund" in lower:
        return "refund policy"
    if "password" in lower:
        return "password reset"
    return message


def _format_kb_fallback(articles: list) -> str:
    if not articles:
        return (
            "I couldn't find specific information on that topic. "
            "Please contact our support team for further assistance."
        )
    article = articles[0]
    content = article.content.replace("StreamRental", "our service").replace("streamrental", "our service")
    return f"{content[:800]}"


def _reply_matches_topic(message: str, reply: str) -> bool:
    lower = message.lower()
    reply_lower = reply.lower()
    if re.search(r"\bdevices?\b", lower):
        return re.search(r"\bdevices?\b", reply_lower) is not None
    if "refund" in lower:
        return "refund" in reply_lower
    if "password" in lower:
        return "password" in reply_lower
    return True


async def handle(
    conversation_id: str,
    customer_id: int,
    message: str,
    intent: str = "general_knowledge",
    history: list[dict[str, str]] | None = None,
) -> dict:
    """Handle a general knowledge question."""
    result = await run_agent_with_tools(
        agent_name="knowledge_agent",
        system_prompt=SYSTEM_PROMPT,
        user_message=message,
        conversation_id=conversation_id,
        customer_id=customer_id,
        tools_schema=TOOLS_SCHEMA,
        tool_dispatch=TOOL_DISPATCH,
        intent=intent,
        history=history,
    )
    tools_used = list(result.get("tools_used", []))
    reply = result.get("reply", "")

    needs_fallback = (
        "search_knowledge_base" not in tools_used
        or "encountered an error" in reply.lower()
        or not _reply_matches_topic(message, reply)
    )
    if needs_fallback:
        articles = await search_knowledge_base(
            conversation_id=conversation_id,
            query=_kb_query_for_message(message),
        )
        tools_used.append("search_knowledge_base")
        reply = _format_kb_fallback(articles)

    reply = _unwrap_reply(reply.replace("StreamRental", "our service").replace("streamrental", "our service"))
    result["reply"] = reply
    result["tools_used"] = tools_used
    return result
