"""Response schemas for the support API."""

from typing import Any

from pydantic import BaseModel, Field, model_validator


class TokenUsage(BaseModel):
    """Token usage statistics for a single request."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


class ChatResponse(BaseModel):
    """Response from the support assistant.

    The assignment-required fields are exposed alongside the original
    backwards-compatible aliases used by the first implementation.
    """

    conversation_id: str = Field(..., description="Conversation session ID")
    intent: str = Field(default="", description="Classified intent of the message")
    selected_agent: str = Field(
        default="", description="Name of the agent selected by the router"
    )
    answer: str = Field(default="", description="The assistant's response message")
    confidence: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Triage confidence score"
    )
    tools_used: list[str] = Field(
        default_factory=list, description="List of tools invoked during processing"
    )
    citations: list[str] = Field(
        default_factory=list, description="Sources used to support the answer"
    )
    next_action: str = Field(
        default="respond", description="Recommended next step after this response"
    )
    guardrail_result: dict[str, Any] = Field(
        default_factory=dict, description="Input/output guardrail decision metadata"
    )

    # Backward-compatible aliases retained for existing tests and clients.
    agent: str = Field(default="", description="Alias for selected_agent")
    reply: str = Field(default="", description="Alias for answer")
    guardrail_triggered: bool = Field(
        default=False, description="Whether a guardrail was triggered"
    )
    token_usage: TokenUsage = Field(default_factory=TokenUsage)

    @model_validator(mode="after")
    def sync_legacy_aliases(self) -> "ChatResponse":
        """Keep legacy and assignment field names in sync."""
        if not self.selected_agent and self.agent:
            self.selected_agent = self.agent
        if not self.agent and self.selected_agent:
            self.agent = self.selected_agent
        if not self.answer and self.reply:
            self.answer = self.reply
        if not self.reply and self.answer:
            self.reply = self.answer
        if not self.guardrail_result:
            self.guardrail_result = {
                "triggered": self.guardrail_triggered,
                "safe": not self.guardrail_triggered,
                "reason": "",
            }
        else:
            self.guardrail_triggered = bool(
                self.guardrail_result.get("triggered", self.guardrail_triggered)
            )
        return self


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "ok"
    version: str = "1.0.0"
