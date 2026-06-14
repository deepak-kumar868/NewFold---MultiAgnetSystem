"""
API routes for the Multi-Agent Support Assistant.

Endpoints:
    GET  /api/chat/stream   — SSE streaming chat endpoint
"""

import asyncio
import json

from fastapi import APIRouter, Query
from sse_starlette.sse import EventSourceResponse

from app.orchestration.agent_router import route_request
from app.schemas.request import ChatHistoryMessage, ChatRequest
from app.observability.logger import get_logger

router = APIRouter()
logger = get_logger("api")


@router.get("/chat/stream")
async def chat_stream(
    conversation_id: str = Query(...),
    customer_id: int = Query(...),
    message: str = Query(...),
    history: str = Query("[]", description="JSON array of prior {role, content} turns"),
):
    """
    SSE streaming chat endpoint.

    Streams the agent's response token-by-token as Server-Sent Events.
    Events:
        - {"event": "metadata", "data": {"agent": ..., "intent": ...}}
        - {"event": "token", "data": {"content": "..."}}
        - {"event": "done", "data": {"tools_used": [...], "token_usage": {...}}}
    """

    async def event_generator():
        try:
            parsed_history: list[ChatHistoryMessage] = []
            try:
                raw_history = json.loads(history or "[]")
                if isinstance(raw_history, list):
                    parsed_history = [ChatHistoryMessage(**item) for item in raw_history[-20:]]
            except (json.JSONDecodeError, TypeError, ValueError):
                parsed_history = []

            request = ChatRequest(
                conversation_id=conversation_id,
                customer_id=customer_id,
                message=message,
                history=parsed_history,
            )
            response = await route_request(request)

            # Send metadata
            yield {
                "event": "metadata",
                "data": json.dumps({
                    "agent": response.agent,
                    "intent": response.intent,
                    "conversation_id": response.conversation_id,
                }),
            }

            # Simulate streaming by chunking the reply
            words = response.reply.split(" ")
            for i, word in enumerate(words):
                token = word + (" " if i < len(words) - 1 else "")
                yield {
                    "event": "token",
                    "data": json.dumps({"content": token}),
                }
                await asyncio.sleep(0.03)  # Simulate streaming delay

            # Send completion event
            yield {
                "event": "done",
                "data": json.dumps({
                    "tools_used": response.tools_used,
                    "token_usage": response.token_usage.model_dump(),
                    "guardrail_triggered": response.guardrail_triggered,
                    "confidence": response.confidence,
                    "citations": response.citations or []
                }),
            }

        except Exception as exc:
            logger.error(
                "stream_error",
                conversation_id=conversation_id,
                error=str(exc),
            )
            yield {
                "event": "error",
                "data": json.dumps({"error": str(exc)}),
            }

    return EventSourceResponse(event_generator())
