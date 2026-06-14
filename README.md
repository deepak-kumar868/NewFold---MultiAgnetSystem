# Multi-Agent Support Assistant

AI-powered customer support for **StreamRental**, a fictional movie streaming and rental platform.

Built with **FastAPI**, **Hugging Face Inference**, **SQLAlchemy**, **Server-Sent Events**, and **MCP**.

## What It Does

The app routes each customer message through a multi-agent support workflow:

```text
Client -> API Gateway -> Input Guardrail -> Triage Agent -> Specialist Agent -> Output Guardrail -> SSE Response
```

Specialist agents can search the movie catalog, answer subscription questions, update plans, inspect rental history, search support articles, and create human handoff tickets.

## Agents

| Agent | Role | Tools |
| --- | --- | --- |
| Triage | Classifies intent and routes to a specialist | None |
| Catalog | Movie search and information | `search_movies`, `get_movie_details` |
| Subscription | Plan lookup, cancellation, and upgrades | `get_subscription`, `cancel_subscription`, `upgrade_subscription` |
| Rental History | Past rental questions | `get_rental_history`, `get_rental_details` |
| Knowledge | FAQ and policy questions | `search_knowledge_base` |
| Human Handoff | Escalation to human support | `create_handoff_ticket` |
| Guardrail | Input/output safety checks | None |

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and add a Hugging Face token:

```text
HF_TOKEN=your-huggingface-token
HF_MODEL=Qwen/Qwen2.5-7B-Instruct
DATABASE_URL=sqlite+aiosqlite:///./dev.db
```

You can create a token at [huggingface.co/settings/tokens](https://huggingface.co/settings/tokens).

### 3. Run the Server

```bash
uvicorn app.main:app --reload
```

The server starts at [http://localhost:8000](http://localhost:8000). SQLite tables are created and seeded automatically on startup.

### 4. Use the Browser UI

Open:

```text
http://localhost:8000/
```

The UI uses the streaming chat endpoint and stores local conversation history in the browser.

### 5. Test the API

```bash
curl http://localhost:8000/api/health
```

```bash
curl -N "http://localhost:8000/api/chat/stream?customer_id=1&conversation_id=conv_001&message=Is%20Inception%20available%3F"
```

The stream emits `metadata`, `token`, and `done` events.

### 6. Interactive Docs

Visit [http://localhost:8000/docs](http://localhost:8000/docs) for Swagger UI.

## Project Structure

```text
app/
├── api/routes.py               # SSE chat endpoint
├── agents/
│   ├── base.py                 # Shared specialist-agent runner
│   ├── triage_agent.py         # Intent classification
│   ├── catalog_agent.py        # Catalog queries
│   ├── subscription_agent.py   # Subscription actions
│   ├── rental_history_agent.py # Rental history queries
│   ├── knowledge_agent.py      # KB search
│   ├── human_handoff_agent.py  # Escalation
│   └── guardrail_agent.py      # Safety checks
├── db/                         # SQLAlchemy models, sessions, repository
├── guardrails/validator.py     # Guardrail facade
├── llm/hf_client.py            # Hugging Face chat client and tool loop
├── observability/logger.py     # structlog and token/cost tracking
├── orchestration/agent_router.py
├── schemas/                    # Pydantic request/response models
├── tools/                      # Typed support tools
├── ui.py                       # Browser UI HTML/CSS/JS
└── main.py                     # FastAPI app entrypoint

docs/
├── ai_usage.md
├── design.md
└── implementation_plan.md

evals/                          # JSON eval cases
kb/support_articles.md          # Support knowledge base
mcp_server.py                   # MCP server exposing support tools
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HF_TOKEN` | none | Hugging Face token |
| `HF_MODEL` | `Qwen/Qwen2.5-7B-Instruct` | Chat model |
| `DATABASE_URL` | `sqlite+aiosqlite:///./dev.db` | Async SQLAlchemy database URL |

The Hugging Face client also accepts `HUGGINGFACE_API_KEY`, `HUGGINGFACE_HUB_TOKEN`, and `HUGGINGFACE_MODEL`.

## Running Evals

Start the server first:

```bash
uvicorn app.main:app --reload
```

Then run:

```bash
python3 eval_runner.py --base-url http://localhost:8000
```

The eval runner sends requests through `/api/chat/stream` and checks agent routing, intent classification, tool usage, response terms, and guardrail behavior.

## MCP Server

The project includes a standalone MCP server exposing support tools:

```bash
mcp dev mcp_server.py
```

Or run directly over stdio:

```bash
python3 mcp_server.py
```

Install MCP separately if needed, since it is documented but commented out in `requirements.txt`.

## Docker

Docker Compose runs the app with PostgreSQL:

```bash
docker-compose up --build
```

The compose file passes `HF_TOKEN`, sets `HF_MODEL`, and uses a PostgreSQL `DATABASE_URL`.

## Key Design Decisions

1. **Triage-and-route agents** keep prompts focused and restrict tool access.
2. **Hugging Face chat completions** provide the runtime LLM integration.
3. **Prompt-based JSON tool calls** keep tool dispatch provider-portable.
4. **Typed tool boundaries** keep database actions predictable.
5. **Dual-layer guardrails** combine deterministic checks with LLM review.
6. **SQLite by default** keeps local setup simple; PostgreSQL is available through Docker.
7. **SSE streaming** gives the UI a chat-style response while preserving a structured final event.

## Documentation

- [Architecture & Design](docs/design.md)
- [Implementation Plan](docs/implementation_plan.md)
- [AI Usage](docs/ai_usage.md)
