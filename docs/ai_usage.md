# AI Usage Documentation

This document records how AI tools are used in this project, both during development and at runtime.

## Runtime Environment

- **Python**: 3.11.9 (3.10+ required for MCP support)
- **Framework**: FastAPI with async/await
- **LLM**: Hugging Face Inference Router (OpenAI-compatible)
- **Protocol**: Model Context Protocol (MCP) for tool exposure
- **Database**: SQLite (local) or PostgreSQL (production)

## Runtime AI

The application uses the Hugging Face Inference Router chat-completions API through `app/llm/hf_client.py`.

- Default model: `Qwen/Qwen2.5-7B-Instruct`
- Configurable model: `HF_MODEL` or `HUGGINGFACE_MODEL`
- Required token: `HF_TOKEN`, `HUGGINGFACE_API_KEY`, or `HUGGINGFACE_HUB_TOKEN`
- API shape: OpenAI-compatible chat completions
- Tool calling style: prompt-based JSON tool calls parsed and dispatched by the app

The LLM is used for:

- Intent classification in the triage agent
- Specialist agent responses
- Prompt-based tool selection
- Input and output safety checks where deterministic checks are not enough

The app also includes deterministic fallbacks for common routing and guardrail cases so that simple requests do not always require an LLM call.

## Development AI

AI coding assistance was used to help scaffold and refine the implementation. Generated or assisted content was reviewed manually before being kept.

### Project Scaffolding

- FastAPI application structure
- SQLAlchemy async database layer
- Pydantic request and response schemas
- Docker and Docker Compose setup
- Documentation drafts

### Agent Implementation

- Triage-and-route orchestration flow
- Specialist agent prompts
- Prompt format for JSON tool calls
- Tool dispatch loop and response sanitization
- Token usage aggregation across guardrail, triage, and specialist steps

### Tool Contracts

- Pydantic-style typed inputs and outputs for support tools
- Tool schemas exposed to the LLM prompt
- Internal repository methods for catalog, subscription, rental, knowledge base, and handoff actions
- MCP wrappers in `mcp_server.py`

### Guardrails

- Rule-based checks for prompt injection, blocked topics, and sensitive output
- LLM safety classifier prompts for contextual review
- Output sanitization when a response is considered unsafe

### Evals

- Eval case structure in `evals/eval_*.json`
- SSE eval runner in `eval_runner.py`
- Checks for routed agent, intent, tool usage, required response terms, excluded response terms, and guardrail behavior

## Human Review

The following areas were reviewed manually:

1. Database schema, seed data, and demo customer state
2. Repository queries and async SQLAlchemy session handling
3. Agent routing flow from guardrail to triage to specialist to output guardrail
4. Tool argument validation and database side effects
5. SSE response contract used by the browser UI and eval runner
6. MCP tool exposure
7. Documentation consistency with the implemented Hugging Face runtime

## Not AI-Generated

- Core product framing for StreamRental
- Final architecture choices
- Safety policy boundaries
- Final eval acceptance criteria
- Knowledge base article intent and business-policy content
- Deployment configuration decisions

## Validation Expectations

Before relying on AI-assisted changes, run:

```bash
python3 -m compileall app mcp_server.py eval_runner.py
uvicorn app.main:app --reload
python3 eval_runner.py --base-url http://localhost:8000
```

The eval runner requires a working Hugging Face token unless the relevant paths are mocked or bypassed.
