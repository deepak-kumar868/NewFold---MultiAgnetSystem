"""
Multi-Agent Support Assistant — Application Entrypoint.

FastAPI application with lifespan management for database initialization
and seed data loading.
"""

from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

load_dotenv()

from app.api.routes import router
from app.db.connection import init_db, close_db, get_session
from app.db.repository import seed_data
from app.observability.logger import get_logger
from app.schemas.response import HealthResponse
from app.ui import INDEX_HTML

logger = get_logger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan — init DB and seed data on startup, cleanup on shutdown."""
    logger.info("application_starting")

    # Initialize database tables
    await init_db()
    logger.info("database_initialized")

    # Seed demo data
    async with get_session() as session:
        await seed_data(session)
    logger.info("seed_data_loaded")

    yield

    # Shutdown
    await close_db()
    logger.info("application_stopped")


app = FastAPI(
    title="Multi-Agent Support Assistant",
    description=(
        "AI-powered customer support for StreamRental — "
        "a fictional movie streaming and rental platform. "
        "Uses multiple specialized agents with Hugging Face function-style tool calling."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins for dev
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(router, prefix="/api")


@app.get("/")
async def root() -> HTMLResponse:
    """Browser UI for the support assistant."""
    return HTMLResponse(INDEX_HTML)


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse()


@app.get("/api/info")
async def api_info():
    """Machine-readable API info."""
    return {
        "service": "Multi-Agent Support Assistant",
        "version": "1.0.0",
        "ui": "/",
        "docs": "/docs",
        "endpoints": {
            "health": "GET /api/health",
            "chat_stream": "GET /api/chat/stream (SSE streaming)",
        },
    }
