from __future__ import annotations
"""MCP-ready tool contract metadata.

These contracts document the stable boundary around each support tool: what it
is called, who owns it, what input/output shape it expects, and how failures
should be interpreted by callers.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.tools.catalog_tool import MovieDetail, MovieResult, SearchMoviesInput
from app.tools.handoff_tool import HandoffInput, TicketResult
from app.tools.kb_tool import KBArticle
from app.tools.rental_tool import RentalDetail, RentalRecord
from app.tools.subscription_tool import CancelResult, SubscriptionInfo, UpgradeResult


class GetMovieDetailsInput(BaseModel):
    movie_id: int = Field(..., description="Movie ID to look up")


class GetSubscriptionInput(BaseModel):
    customer_id: int = Field(..., description="Customer ID to look up")


class CancelSubscriptionInput(BaseModel):
    customer_id: int = Field(..., description="Customer ID whose subscription is cancelled")


class UpgradeSubscriptionInput(BaseModel):
    customer_id: int = Field(..., description="Customer ID whose subscription is upgraded")
    new_plan: Literal["basic", "standard", "premium"] = Field(
        ..., description="Target subscription plan"
    )


class GetRentalHistoryInput(BaseModel):
    customer_id: int = Field(..., description="Customer ID to look up")
    limit: int = Field(10, description="Maximum number of rental records to return")


class GetRentalDetailsInput(BaseModel):
    rental_id: int = Field(..., description="Rental transaction ID to look up")


class SearchKnowledgeBaseInput(BaseModel):
    query: str = Field(..., description="Knowledge base search query")
    top_k: int = Field(3, description="Maximum number of articles to return")


class ToolContract(BaseModel):
    name: str
    description: str
    input_schema: dict[str, Any]
    output_schema: dict[str, Any]
    error_behavior: str
    auth_requirement: str
    ownership_boundary: str
    database_backed: bool


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    return model.model_json_schema()


def _array_schema(model: type[BaseModel]) -> dict[str, Any]:
    return {"type": "array", "items": _schema(model)}


TOOL_CONTRACTS: dict[str, ToolContract] = {
    "search_movies": ToolContract(
        name="search_movies",
        description="Search the movie catalog by title keyword, genre, or release year.",
        input_schema=_schema(SearchMoviesInput),
        output_schema=_array_schema(MovieResult),
        error_behavior="Raises an exception for database/session failures; otherwise returns an empty list when no movies match.",
        auth_requirement="Requires trusted application or MCP client context; customer-specific authorization is not required.",
        ownership_boundary="Catalog database read access only; no subscription, rental, ticket, or account mutation.",
        database_backed=True,
    ),
    "get_movie_details": ToolContract(
        name="get_movie_details",
        description="Get detailed information about a specific movie by ID.",
        input_schema=_schema(GetMovieDetailsInput),
        output_schema={"anyOf": [_schema(MovieDetail), {"type": "null"}]},
        error_behavior="Raises an exception for database/session failures; returns null when the movie ID does not exist.",
        auth_requirement="Requires trusted application or MCP client context; customer-specific authorization is not required.",
        ownership_boundary="Catalog database read access only.",
        database_backed=True,
    ),
    "get_subscription": ToolContract(
        name="get_subscription",
        description="Get the active subscription for a customer.",
        input_schema=_schema(GetSubscriptionInput),
        output_schema={"anyOf": [_schema(SubscriptionInfo), {"type": "null"}]},
        error_behavior="Raises an exception for database/session failures; returns null when the customer has no active subscription.",
        auth_requirement="Requires a trusted caller that is authorized for the requested customer_id.",
        ownership_boundary="Subscription database read access for one customer.",
        database_backed=True,
    ),
    "cancel_subscription": ToolContract(
        name="cancel_subscription",
        description="Cancel a customer's active subscription.",
        input_schema=_schema(CancelSubscriptionInput),
        output_schema=_schema(CancelResult),
        error_behavior="Returns success=false for missing active subscriptions; raises an exception for database/session failures.",
        auth_requirement="Requires confirmed customer intent and trusted caller authorization for the requested customer_id.",
        ownership_boundary="Subscription database mutation for one customer's active subscription.",
        database_backed=True,
    ),
    "upgrade_subscription": ToolContract(
        name="upgrade_subscription",
        description="Upgrade a customer's subscription to a supported plan.",
        input_schema=_schema(UpgradeSubscriptionInput),
        output_schema=_schema(UpgradeResult),
        error_behavior="Returns success=false for invalid plans or missing active subscriptions; raises an exception for database/session failures.",
        auth_requirement="Requires confirmed customer intent and trusted caller authorization for the requested customer_id.",
        ownership_boundary="Subscription database mutation for one customer's active subscription.",
        database_backed=True,
    ),
    "get_rental_history": ToolContract(
        name="get_rental_history",
        description="Get a customer's rental history, most recent first.",
        input_schema=_schema(GetRentalHistoryInput),
        output_schema=_array_schema(RentalRecord),
        error_behavior="Raises an exception for database/session failures; returns an empty list when no rentals exist.",
        auth_requirement="Requires trusted caller authorization for the requested customer_id.",
        ownership_boundary="Rental database read access for one customer.",
        database_backed=True,
    ),
    "get_rental_details": ToolContract(
        name="get_rental_details",
        description="Get details for a specific rental transaction.",
        input_schema=_schema(GetRentalDetailsInput),
        output_schema={"anyOf": [_schema(RentalDetail), {"type": "null"}]},
        error_behavior="Raises an exception for database/session failures; returns null when the rental ID does not exist.",
        auth_requirement="Requires trusted caller authorization for the customer who owns the rental.",
        ownership_boundary="Rental database read access for one rental transaction.",
        database_backed=True,
    ),
    "search_knowledge_base": ToolContract(
        name="search_knowledge_base",
        description="Search local support articles for policy and help content.",
        input_schema=_schema(SearchKnowledgeBaseInput),
        output_schema=_array_schema(KBArticle),
        error_behavior="Returns an empty list when there are no matching articles or the knowledge base is unavailable.",
        auth_requirement="No customer auth required; safe for trusted application or MCP client context.",
        ownership_boundary="Read-only access to kb/support_articles.md.",
        database_backed=False,
    ),
    "create_handoff_ticket": ToolContract(
        name="create_handoff_ticket",
        description="Create a support ticket for human follow-up.",
        input_schema=_schema(HandoffInput),
        output_schema=_schema(TicketResult),
        error_behavior="Raises an exception for database/session failures.",
        auth_requirement="Requires trusted caller authorization for the requested customer_id.",
        ownership_boundary="Support ticket database creation only.",
        database_backed=True,
    ),
}


def tool_contracts_json() -> list[dict[str, Any]]:
    """Return all tool contracts as JSON-serializable dictionaries."""
    return [contract.model_dump() for contract in TOOL_CONTRACTS.values()]


def llm_tool_schema(tool_name: str) -> dict[str, Any]:
    """Return an OpenAI-style function schema derived from a tool contract."""
    contract = TOOL_CONTRACTS[tool_name]
    input_schema = dict(contract.input_schema)
    properties = dict(input_schema.get("properties", {}))
    required = list(input_schema.get("required", []))

    # conversation_id is supplied by the runtime/MCP adapter, not by the LLM.
    properties.pop("conversation_id", None)
    required = [item for item in required if item != "conversation_id"]

    parameters = {
        "type": "object",
        "properties": properties,
        "required": required,
    }
    if "$defs" in input_schema:
        parameters["$defs"] = input_schema["$defs"]

    return {
        "type": "function",
        "function": {
            "name": contract.name,
            "description": contract.description,
            "parameters": parameters,
        },
    }


def llm_tool_schemas(tool_names: list[str]) -> list[dict[str, Any]]:
    """Return OpenAI-style function schemas for a list of contract names."""
    return [llm_tool_schema(tool_name) for tool_name in tool_names]
