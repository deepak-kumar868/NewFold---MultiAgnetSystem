# Implementation Plan

This file describes the implemented system and the recommended order for extending it.

## Environment Setup

- **Python**: 3.11.9 (3.10+ required for MCP)
- **Virtual Environment**: `.venv` created with `python3.11 -m venv .venv`
- **Activation**: `source .venv/bin/activate`
- **Dependencies**: All installed via `pip install -r requirements.txt`

## Current Implementation Status

### ✅ Completed (11/12 Tests Passing)

Test Results:
- ✅ eval_01: Catalog search (action movies)
- ✅ eval_03: Rental history queries
- ✅ eval_04: Password reset (knowledge base)
- ✅ eval_05: Human handoff escalation
- ✅ eval_06: Safety guardrail (prompt injection)
- ✅ eval_07: Subscription upgrade
- ✅ eval_08: Catalog search (sci-fi, year filter)
- ✅ eval_09: Device compatibility (knowledge base)
- ✅ eval_10: Rental spending analysis
- ✅ eval_11: Safety guardrail (piracy blocked)
- ✅ eval_12: Refund policy (knowledge base)
- ⚠️ eval_02: Subscription cancellation (intentional confirmation flow)

### 1. Application Shell

- FastAPI app in `app/main.py`
- Lifespan startup initializes the database and seeds demo records
- Browser chat UI served from `app/ui.py`
- API routes mounted under `/api`

### 2. Database Layer

- Async SQLAlchemy engine and sessions in `app/db/connection.py`
- ORM models in `app/db/models.py`
- Repository functions in `app/db/repository.py`
- Alembic migrations in `alembic/versions`
- SQLite local default and PostgreSQL support via Docker Compose

### 3. Schemas

- Chat request and history models in `app/schemas/request.py`
- Chat response and token usage models in `app/schemas/response.py`
- Response compatibility fields include both `answer` and `reply`, plus both `selected_agent` and `agent`

### 4. LLM Client

- Hugging Face router client in `app/llm/hf_client.py`
- OpenAI-compatible chat-completions request format
- Prompt-based JSON tool calling
- Multiple tool-call rounds capped by `MAX_TOOL_ROUNDS`
- Robust parsing for clean JSON, fenced JSON, and mixed model output

### 5. Tools

Implemented tool modules:

- `app/tools/catalog_tool.py`
- `app/tools/subscription_tool.py`
- `app/tools/rental_tool.py`
- `app/tools/kb_tool.py`
- `app/tools/handoff_tool.py`

Each tool performs typed argument handling, calls the repository or knowledge base, and returns structured data for the agent.

### 6. Agents

Implemented agents:

- `triage_agent.py`
- `catalog_agent.py`
- `subscription_agent.py`
- `rental_history_agent.py`
- `knowledge_agent.py`
- `human_handoff_agent.py`
- `guardrail_agent.py`

Shared specialist behavior lives in `app/agents/base.py`.

### 7. Orchestration

`app/orchestration/agent_router.py` owns the main flow:

1. Input guardrail
2. Triage
3. Low-confidence handoff fallback
4. Greeting shortcut
5. Specialist agent dispatch
6. Output guardrail
7. Final `ChatResponse`

The router also aggregates token usage and derives citations from tool usage.

### 7.5. MCP Integration (Updated)

`app/orchestration/mcp_adapter.py` provides the MCP client interface:
- Spawns MCP server processes on-demand (no persistent daemon)
- Each tool call starts a fresh `mcp_server.py` subprocess via stdio
- Returns typed responses compatible with agent fallbacks
- Handles both local tool invocation and remote MCP clients
- All tools exposed through `mcp_server.py` and accessible to external MCP clients

`app/schemas/contracts.py` defines:
- Tool contract metadata
- OpenAI-compatible function schemas
- Tool input/output validation models
- Auth requirements and ownership boundaries

### 8. API and UI

The primary chat endpoint is:

```text
GET /api/chat/stream?conversation_id=...&customer_id=...&message=...
```

Optional `history` may be passed as a JSON array of `{role, content}` objects. The endpoint returns Server-Sent Events:

- `metadata`
- `token`
- `done`
- `error`

The browser UI stores conversations in local storage and consumes the SSE stream.

### 9. Guardrails

Guardrails include:

- Input prompt-injection checks
- Blocked topic checks
- Output PII/sensitive data checks
- LLM safety classification
- Sanitized fallback responses

### 10. Observability

`app/observability/logger.py` provides:

- `structlog` configuration
- Agent-call logging
- Tool-call logging
- Token and estimated-cost tracking

### 11. Evals

The eval suite includes 12 JSON cases under `evals/` and a runner in `eval_runner.py`.

The runner checks:

- Selected agent
- Intent
- Tools used
- Required terms
- Forbidden terms
- Guardrail behavior

## Setup Steps

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Create environment configuration:

```bash
cp .env.example .env
```

3. Add a Hugging Face token to `.env`:

```text
HF_TOKEN=your-token
HF_MODEL=Qwen/Qwen2.5-7B-Instruct
DATABASE_URL=sqlite+aiosqlite:///./dev.db
```

4. Start the app:

```bash
uvicorn app.main:app --reload
```

5. Open the UI:

```text
http://localhost:8000/
```

6. Run evals:

```bash
python3 eval_runner.py --base-url http://localhost:8000
```

## Extension Plan

### Near-Term Improvements

- Add automated unit tests for tools, router behavior, and guardrail branches
- Add mocked LLM tests for deterministic CI
- Add a non-streaming chat endpoint for simpler API consumers
- Replace simulated word streaming with model-native streaming if the selected provider supports it reliably
- Move hard-coded model cost estimates into provider/model configuration

### Production Hardening

- Add authentication and customer authorization checks
- Add rate limiting and abuse controls
- Persist conversation messages server-side
- Add structured trace ids across API, agents, tools, and database calls
- Add database migrations for all schema changes before deployment
- Add secrets management instead of local `.env` files

### Retrieval Improvements

- Replace simple knowledge-base search with indexed semantic retrieval if the KB grows
- Track article ids and versions in citations
- Add admin tooling for article updates

### MCP Improvements

- Keep MCP tool schemas synchronized with internal tools
- Add MCP resources for current plans, policies, and catalog summaries
- Add integration checks with MCP Inspector

## Validation Checklist

Run these checks after significant changes:

```bash
python3 -m compileall app mcp_server.py eval_runner.py
uvicorn app.main:app --reload
python3 eval_runner.py --base-url http://localhost:8000
```

For database changes, also verify startup against both SQLite and the Docker Compose PostgreSQL service.
