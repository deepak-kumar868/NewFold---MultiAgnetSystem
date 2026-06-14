from __future__ import annotations
"""
Knowledge base tool — search support articles.

Uses simple keyword matching (TF-IDF-like) over the markdown knowledge base.
No heavy RAG pipeline — keeps it lightweight and deterministic.
"""

import os
import re

from pydantic import BaseModel

from app.observability.logger import tool_logged


# ── Typed I/O Models ─────────────────────────────────────────────────────────

class KBArticle(BaseModel):
    title: str
    content: str
    relevance_score: float


# ── Knowledge Base Loader ────────────────────────────────────────────────────

_KB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "kb", "support_articles.md")
_articles_cache: list[dict] | None = None


def _load_articles() -> list[dict]:
    """Parse the markdown KB file into a list of articles."""
    global _articles_cache
    if _articles_cache is not None:
        return _articles_cache

    kb_path = os.path.abspath(_KB_PATH)
    if not os.path.exists(kb_path):
        return []

    with open(kb_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Split by ## headings (each article starts with ##)
    sections = re.split(r"\n## ", content)
    articles = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        lines = section.split("\n", 1)
        title = lines[0].lstrip("# ").strip()
        body = lines[1].strip() if len(lines) > 1 else ""
        if title and body:
            articles.append({"title": title, "content": body})

    _articles_cache = articles
    return _articles_cache


def _score_article(article: dict, query_terms: list[str]) -> float:
    """Simple keyword relevance scoring."""
    text = (article["title"] + " " + article["content"]).lower()
    score = 0.0
    for term in query_terms:
        count = text.count(term.lower())
        if count > 0:
            # Title matches weighted higher
            title_count = article["title"].lower().count(term.lower())
            score += count + (title_count * 3)
    return score


# ── Tool Functions ───────────────────────────────────────────────────────────

@tool_logged("search_knowledge_base")
async def search_knowledge_base(
    conversation_id: str,
    query: str,
    top_k: int = 3,
) -> list[KBArticle]:
    """Search the knowledge base for articles matching the query."""
    articles = _load_articles()
    if not articles:
        return []

    # Tokenize query into terms
    query_terms = [t for t in re.split(r"\W+", query.lower()) if len(t) > 2]
    if not query_terms:
        return []

    # Score and rank
    scored = []
    for article in articles:
        score = _score_article(article, query_terms)
        if score > 0:
            scored.append((article, score))

    scored.sort(key=lambda x: x[1], reverse=True)

    return [
        KBArticle(
            title=article["title"],
            content=article["content"][:500],  # Truncate for context window
            relevance_score=round(score, 2),
        )
        for article, score in scored[:top_k]
    ]


# ── OpenAI Function Schemas ─────────────────────────────────────────────────

KB_TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge_base",
            "description": "Search the support knowledge base for articles answering common questions about the platform.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "The search query"},
                },
                "required": ["query"],
            },
        },
    },
]
