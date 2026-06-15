# Architecture & Design

## Overview

The Multi-Agent Support Assistant is an AI customer-support system for **StreamRental**, a fictional movie streaming and rental platform. It uses a triage-and-route agent architecture, typed database-backed tools, SSE streaming, and **Model Context Protocol (MCP)** for exposing support capabilities.

**Requirements**: Python 3.10+ (3.11+ recommended for full MCP support)

The runtime LLM integration is Hugging Face Inference Router with an OpenAI-compatible chat-completions interface. The default model is `Qwen/Qwen2.5-7B-Instruct`, configurable through environment variables.

## Architecture Diagram

```text
Client / Browser UI
        |
        v
FastAPI Gateway
GET /api/chat/stream
app/api/routes.py
        |
        v
Agent Router
app/orchestration/agent_router.py
        |
        +--> Input Guardrail
        |
        +--> Triage Agent
        |    classifies intent
        |
        +--> Specialist Agent
        |    catalog | subscription | rental history | knowledge | handoff
        |
        +--> Output Guardrail
        |
        v
SSE Response
metadata -> token -> done

Specialist agents call typed tools:
catalog_tool | subscription_tool | rental_tool | kb_tool | handoff_tool
        |
        v
Async SQLAlchemy repository
        |
        v
SQLite by default / PostgreSQL through Docker Compose
customers | movies | subscriptions | rentals | support_tickets
```

## Request Flow

1. The browser UI or API client opens `GET /api/chat/stream`.
2. The route parses `conversation_id`, `customer_id`, `message`, and optional JSON chat `history`.
3. The input guardrail checks prompt injection, blocked topics, and other safety concerns.
4. The triage agent classifies the request into a supported intent.
5. Low-confidence non-handoff classifications are routed to human handoff.
6. A specialist agent receives the message, history, customer id, and only its relevant tool schemas.
7. The Hugging Face client asks the model for either a JSON tool call or a final JSON reply.
8. Tool calls are dispatched to internal async functions and database-backed repositories.
9. The final reply is checked by the output guardrail.
10. The API streams metadata, word-chunked tokens, and a final `done` event with tools, citations, confidence, and token usage.

## Agents

| Agent | Intent | Tools | Role |
| --- | --- | --- | --- |
| Triage | routing | None | Classifies the customer request |
| Catalog | `catalog_inquiry` | `search_movies`, `get_movie_details` | Answers movie availability and catalog questions |
| Subscription | `subscription_management` | `get_subscription`, `cancel_subscription`, `upgrade_subscription` | Handles plan lookup and plan changes |
| Rental History | `rental_history` | `get_rental_history`, `get_rental_details` | Answers past rental questions |
| Knowledge | `general_knowledge` | `search_knowledge_base` | Answers FAQ and policy questions |
| Human Handoff | `human_handoff` | `create_handoff_ticket` | Creates escalation tickets |
| Guardrail | safety | None | Validates input and output |

The router also handles greetings directly after triage, without invoking a specialist agent.

## Design Decisions

### Triage-and-Route

The system uses a dedicated triage step instead of giving every tool to one large agent. This keeps prompts smaller, limits tool access by domain, and makes eval failures easier to diagnose.

### Prompt-Based Tool Calling

The Hugging Face router is used through a chat-completions API. Tools are described in the prompt, and the model is instructed to return strict JSON:

- `{"type":"tool_call","name":"...","arguments":{...}}`
- `{"type":"reply","content":"..."}`

`app/llm/hf_client.py` parses clean JSON, fenced JSON, and mixed text with embedded JSON. The app sanitizes final replies so tool-call JSON does not leak to users.

### Typed Tool Boundary

Each tool module owns its request and response contract and delegates data access to the repository layer. This keeps agent prompts separate from database details and gives MCP wrappers the same stable surface.

### MCP Integration (On-Demand)

Tools are exposed through the **Model Context Protocol (MCP)** via `app/orchestration/mcp_adapter.py`. The adapter:
- Spawns MCP server processes on-demand for each tool call (no persistent daemon)
- Uses stdio transport for MCP communication
- Returns typed responses compatible with both agents and MCP clients
- Automatically starts `mcp_server.py` as a subprocess when needed
- Each tool call gets a fresh MCP server instance, then exits

### Dual-Layer Guardrails

Guardrails combine fast deterministic checks with an LLM-based safety classifier:

- Rule-based checks catch obvious prompt injection, blocked content, and sensitive output.
- LLM checks provide context-sensitive review when the deterministic layer does not block.
- If output is unsafe, the router replaces it with a sanitized response and marks `guardrail_triggered`.

### Database Choice

SQLite is the default for local development through `sqlite+aiosqlite:///./dev.db`. Docker Compose supplies PostgreSQL for production-like runs. The schema is intentionally compact and domain-specific rather than a full external media-rental dataset.

### Streaming API

The current API streams a fully generated response as SSE events. The backend first completes the orchestration flow, then emits:

- `metadata`: selected agent, intent, conversation id
- `token`: word chunks of the final reply
- `done`: tools used, token usage, guardrail flag, confidence, citations
- `error`: stream failures

### Observability

`structlog` is used for JSON-style event logging. The app records request ids, agent/tool names, latency, token counts, estimated cost, and errors. Cost estimation is centralized in `app/observability/logger.py`.

## Data Model

| Table | Purpose |
| --- | --- |
| `customers` | Demo users |
| `movies` | Searchable catalog |
| `subscriptions` | Active/cancelled customer plans |
| `rentals` | Rental history and amounts |
| `support_tickets` | Human handoff records |

Startup initializes tables and seeds demo data. Customer `1` is reset to an active premium subscription so repeated demos and evals begin from a predictable state.

## External Interfaces

- Browser UI: `GET /`
- Health check: `GET /api/health`
- API info: `GET /api/info`
- Chat stream: `GET /api/chat/stream`
- Swagger docs: `GET /docs`
- MCP server: `python3 mcp_server.py` or `mcp dev mcp_server.py`

## Runtime Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `HF_TOKEN` | none | Hugging Face token |
| `HF_MODEL` | `Qwen/Qwen2.5-7B-Instruct` | Chat model id |
| `DATABASE_URL` | `sqlite+aiosqlite:///./dev.db` | SQLAlchemy async database URL |

Alternative Hugging Face token variables are also accepted: `HUGGINGFACE_API_KEY` and `HUGGINGFACE_HUB_TOKEN`.
