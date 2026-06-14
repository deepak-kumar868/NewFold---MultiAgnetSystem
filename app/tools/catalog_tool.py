from __future__ import annotations
"""
Catalog tool — search and retrieve movie information.

Typed inputs/outputs with automatic logging via @tool_logged.
"""

from pydantic import BaseModel, Field

from app.db.connection import get_session
from app.db import repository
from app.observability.logger import tool_logged


# ── Typed I/O Models ─────────────────────────────────────────────────────────

class SearchMoviesInput(BaseModel):
    query: str | None = Field(None, description="Title keyword to search for")
    genre: str | None = Field(None, description="Genre filter (e.g. Action, Sci-Fi)")
    year: int | None = Field(None, description="Release year filter")


class MovieResult(BaseModel):
    id: int
    title: str
    genre: str
    year: int
    rating: float
    rental_price: float
    is_available: bool


class MovieDetail(MovieResult):
    description: str


# ── Tool Functions ───────────────────────────────────────────────────────────

@tool_logged("search_movies")
async def search_movies(
    conversation_id: str,
    query: str | None = None,
    genre: str | None = None,
    year: int | None = None,
) -> list[MovieResult]:
    """Search the movie catalog by keyword, genre, or year."""
    async with get_session() as session:
        movies = await repository.search_movies(session, query=query, genre=genre, year=year)
        return [
            MovieResult(
                id=m.id,
                title=m.title,
                genre=m.genre,
                year=m.year,
                rating=m.rating,
                rental_price=m.rental_price,
                is_available=m.is_available,
            )
            for m in movies
        ]


@tool_logged("get_movie_details")
async def get_movie_details(
    conversation_id: str,
    movie_id: int,
) -> MovieDetail | None:
    """Get detailed information about a specific movie."""
    async with get_session() as session:
        movie = await repository.get_movie_by_id(session, movie_id)
        if not movie:
            return None
        return MovieDetail(
            id=movie.id,
            title=movie.title,
            genre=movie.genre,
            year=movie.year,
            rating=movie.rating,
            rental_price=movie.rental_price,
            is_available=movie.is_available,
            description=movie.description,
        )


# ── OpenAI Function Schemas ─────────────────────────────────────────────────

CATALOG_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_movies",
            "description": "Search the movie catalog by title keyword, genre, or release year.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Title keyword to search for"},
                    "genre": {"type": "string", "description": "Genre filter (e.g. Action, Sci-Fi, Drama)"},
                    "year": {"type": "integer", "description": "Release year filter"},
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_movie_details",
            "description": "Get detailed information about a specific movie by its ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "movie_id": {"type": "integer", "description": "The movie ID"},
                },
                "required": ["movie_id"],
            },
        },
    },
]
