"""Request schemas for the support API."""

from typing import Literal

from pydantic import BaseModel, Field


class ChatHistoryMessage(BaseModel):
    """A single turn in the conversation history."""

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    """Incoming chat message from a customer."""

    conversation_id: str = Field(
        ..., description="Unique identifier for the conversation session"
    )
    customer_id: int = Field(..., description="ID of the customer sending the message")
    message: str = Field(
        ..., min_length=1, max_length=2000, description="The customer's message"
    )
    history: list[ChatHistoryMessage] = Field(
        default_factory=list,
        description="Prior user/assistant turns for multi-turn context",
    )
