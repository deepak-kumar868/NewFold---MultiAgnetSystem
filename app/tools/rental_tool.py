from __future__ import annotations
"""
Rental tool — retrieve customer rental history and details.

Typed inputs/outputs with automatic logging via @tool_logged.
"""

from pydantic import BaseModel

from app.db.connection import get_session
from app.db import repository
from app.observability.logger import tool_logged


# ── Typed I/O Models ─────────────────────────────────────────────────────────

class RentalRecord(BaseModel):
    id: int
    customer_id: int
    movie_id: int
    movie_title: str | None = None
    rented_at: str
    returned_at: str | None = None
    amount: float


class RentalDetail(RentalRecord):
    movie_genre: str | None = None
    movie_year: int | None = None


# ── Tool Functions ───────────────────────────────────────────────────────────

@tool_logged("get_rental_history")
async def get_rental_history(
    conversation_id: str,
    customer_id: int,
    limit: int = 10,
) -> list[RentalRecord]:
    """Get the rental history for a customer, most recent first."""
    async with get_session() as session:
        rentals = await repository.get_rental_history(session, customer_id, limit=limit)
        results = []
        for r in rentals:
            # Eagerly load movie title
            movie = await repository.get_movie_by_id(session, r.movie_id)
            results.append(
                RentalRecord(
                    id=r.id,
                    customer_id=r.customer_id,
                    movie_id=r.movie_id,
                    movie_title=movie.title if movie else None,
                    rented_at=r.rented_at.isoformat(),
                    returned_at=r.returned_at.isoformat() if r.returned_at else None,
                    amount=r.amount,
                )
            )
        return results


@tool_logged("get_rental_details")
async def get_rental_details(
    conversation_id: str,
    rental_id: int,
) -> RentalDetail | None:
    """Get detailed information about a specific rental."""
    async with get_session() as session:
        rental = await repository.get_rental_by_id(session, rental_id)
        if not rental:
            return None
        movie = await repository.get_movie_by_id(session, rental.movie_id)
        return RentalDetail(
            id=rental.id,
            customer_id=rental.customer_id,
            movie_id=rental.movie_id,
            movie_title=movie.title if movie else None,
            movie_genre=movie.genre if movie else None,
            movie_year=movie.year if movie else None,
            rented_at=rental.rented_at.isoformat(),
            returned_at=rental.returned_at.isoformat() if rental.returned_at else None,
            amount=rental.amount,
        )


# ── OpenAI Function Schemas ─────────────────────────────────────────────────

RENTAL_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "get_rental_history",
            "description": "Get the rental history for a customer, showing movies they have rented.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer", "description": "The customer ID"},
                    "limit": {"type": "integer", "description": "Max number of rentals to return (default 10)"},
                },
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_rental_details",
            "description": "Get detailed information about a specific rental transaction.",
            "parameters": {
                "type": "object",
                "properties": {
                    "rental_id": {"type": "integer", "description": "The rental ID"},
                },
                "required": ["rental_id"],
            },
        },
    },
]
