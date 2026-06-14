from __future__ import annotations
"""Hugging Face Inference client (OpenAI-compatible chat API)."""

import json
import os
import asyncio
from typing import Any, Awaitable, Callable

import httpx

HF_CHAT_URL = "https://router.huggingface.co/v1/chat/completions"
DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"
MAX_TOOL_ROUNDS = 5


def get_api_key() -> str:
    return (
        os.getenv("HF_TOKEN")
        or os.getenv("HUGGINGFACE_API_KEY")
        or os.getenv("HUGGINGFACE_HUB_TOKEN")
        or ""
    )


def get_model() -> str:
    return os.getenv("HF_MODEL") or os.getenv("HUGGINGFACE_MODEL") or DEFAULT_MODEL


def _strip_json_fence(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1]
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    return text


def _usage_from_response(data: dict) -> dict[str, int]:
    usage = data.get("usage") or {}
    prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
    completion_tokens = int(usage.get("completion_tokens", 0) or 0)
    total_tokens = int(usage.get("total_tokens", 0) or prompt_tokens + completion_tokens)
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def _merge_usage(total: dict[str, int], new: dict[str, int]) -> dict[str, int]:
    return {
        "prompt_tokens": total["prompt_tokens"] + new["prompt_tokens"],
        "completion_tokens": total["completion_tokens"] + new["completion_tokens"],
        "total_tokens": total["total_tokens"] + new["total_tokens"],
    }


def _history_to_messages(
    history: list[dict[str, str]] | None,
    user_message: str,
) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for item in history or []:
        role = item.get("role", "user")
        content = (item.get("content") or "").strip()
        if not content:
            continue
        messages.append(
            {
                "role": "user" if role == "user" else "assistant",
                "content": content,
            }
        )
    messages.append({"role": "user", "content": user_message})
    return messages


def _tools_prompt(tools_schema: list[dict]) -> str:
    tools = []
    for tool in tools_schema:
        fn = tool.get("function", {})
        tools.append(
            {
                "name": fn.get("name"),
                "description": fn.get("description", ""),
                "parameters": fn.get("parameters", {}),
            }
        )
    return (
        "\n\nTool calling rules:\n"
        "- Respond with ONLY valid JSON. No markdown fences or extra text.\n"
        '- To call a tool: {"type":"tool_call","name":"<tool_name>","arguments":{...}}\n'
        '- Alternate tool format also accepted: {"type":"tool_call","tool_name":"<tool_name>","arguments":{...}}\n'
        '- To answer the customer: {"type":"reply","content":"<message>"}\n'
        "- Never send raw tool JSON as the final customer-facing reply.\n"
        f"Available tools:\n{json.dumps(tools, indent=2)}"
    )


def _find_json_objects(text: str) -> list[tuple[int, int, dict]]:
    """Find all top-level JSON objects in text. Returns [(start, end, parsed_dict)]."""
    results = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == '{':
            depth = 0
            j = i
            while j < n:
                if text[j] == '{':
                    depth += 1
                elif text[j] == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            obj = json.loads(text[i:j + 1])
                            if isinstance(obj, dict):
                                results.append((i, j + 1, obj))
                        except json.JSONDecodeError:
                            pass
                        i = j + 1
                        break
                j += 1
            else:
                i += 1
        else:
            i += 1
    return results


def _text_without_spans(text: str, spans: list[tuple[int, int]]) -> str:
    """Remove character spans from text, returning the remaining content."""
    if not spans:
        return text
    parts = []
    last = 0
    for start, end in sorted(spans):
        parts.append(text[last:start])
        last = end
    parts.append(text[last:])
    cleaned = ''.join(parts)
    lines = [line for line in cleaned.split('\n') if line.strip()]
    return '\n'.join(lines).strip()


def _sanitize_reply(text: str) -> str:
    """Strip residual tool-call or reply-wrapper JSON from user-facing text."""
    json_objects = _find_json_objects(text)
    if not json_objects:
        return text

    spans_to_remove = []
    for start, end, obj in json_objects:
        obj_type = str(obj.get("type", "")).lower()
        if obj_type == "tool_call" or ("name" in obj and "arguments" in obj):
            spans_to_remove.append((start, end))
        elif obj_type == "reply" and obj.get("content"):
            # Unwrap reply wrappers — use the content directly
            spans_to_remove.append((start, end))

    if not spans_to_remove:
        return text

    # If the ONLY content is a reply wrapper, return its content
    for _, _, obj in json_objects:
        if str(obj.get("type", "")).lower() == "reply" and obj.get("content"):
            remaining = _text_without_spans(text, [(s, e) for s, e, _ in json_objects])
            if not remaining:
                return str(obj["content"]).strip()

    return _text_without_spans(text, spans_to_remove)


def _parse_agent_response(raw: str) -> dict[str, Any]:
    """Parse LLM response, handling both clean JSON and mixed text+JSON."""
    text = _strip_json_fence(raw)

    # Fast path: entire response is valid JSON
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Slow path: scan for embedded JSON objects in mixed text
    json_objects = _find_json_objects(text)
    if not json_objects:
        return {"type": "reply", "content": raw.strip()}

    # Prioritize tool_call objects
    for start, end, obj in json_objects:
        if str(obj.get("type", "")).lower() == "tool_call":
            surrounding = _text_without_spans(
                text, [(start, end)]
            )
            if surrounding:
                obj["_surrounding_text"] = surrounding
            return obj

    # Check for reply objects
    for start, end, obj in json_objects:
        if str(obj.get("type", "")).lower() == "reply":
            return obj

    # Check for tool calls without explicit type field
    for start, end, obj in json_objects:
        if "name" in obj and "arguments" in obj:
            obj.setdefault("type", "tool_call")
            surrounding = _text_without_spans(text, [(start, end)])
            if surrounding:
                obj["_surrounding_text"] = surrounding
            return obj

    return {"type": "reply", "content": raw.strip()}


def _extract_tool_call(parsed: dict[str, Any]) -> tuple[str | None, dict[str, Any]]:
    """Extract tool name and arguments from assorted LLM JSON formats."""
    if not isinstance(parsed, dict):
        return None, {}

    response_type = str(parsed.get("type", "")).lower()
    if response_type == "reply":
        return None, {}

    fn_name = (
        parsed.get("name")
        or parsed.get("tool")
        or parsed.get("tool_name")
        or parsed.get("function")
        or parsed.get("function_name")
    )
    fn_args = (
        parsed.get("arguments")
        or parsed.get("args")
        or parsed.get("parameters")
        or parsed.get("input")
        or {}
    )
    if fn_name:
        if not isinstance(fn_args, dict):
            fn_args = {}
        return str(fn_name), fn_args

    nested = parsed.get("tool_call") or parsed.get("function_call")
    if isinstance(nested, dict):
        return _extract_tool_call(nested)

    fn_block = parsed.get("function")
    if isinstance(fn_block, dict):
        block_name = fn_block.get("name") or fn_block.get("tool_name")
        block_args = fn_block.get("arguments") or fn_block.get("args") or {}
        if block_name:
            if not isinstance(block_args, dict):
                block_args = {}
            return str(block_name), block_args

    return None, {}


def _unwrap_reply(text: str) -> str:
    """Extract customer-facing text from nested JSON reply envelopes."""
    candidate = text.strip()
    for _ in range(3):
        parsed = _parse_agent_response(candidate)
        if _extract_tool_call(parsed)[0]:
            break
        if str(parsed.get("type", "")).lower() == "reply":
            inner = parsed.get("content") or parsed.get("reply")
            if inner is not None:
                inner_text = str(inner).strip()
                if inner_text and inner_text != candidate:
                    candidate = inner_text
                    continue
        break
    return candidate


async def _execute_tool_call(
    *,
    fn_name: str,
    fn_args: dict[str, Any],
    tool_dispatch: dict[str, Callable[..., Awaitable[Any]]],
    conversation_id: str,
    customer_id: int,
    get_param_names: Callable[[Callable], list[str]],
) -> dict[str, Any]:
    if fn_name not in tool_dispatch:
        return {"error": f"Unknown tool: {fn_name}"}

    if "conversation_id" in get_param_names(tool_dispatch[fn_name]):
        fn_args["conversation_id"] = conversation_id
    if "customer_id" in get_param_names(tool_dispatch[fn_name]) and "customer_id" not in fn_args:
        fn_args["customer_id"] = customer_id

    try:
        result = await tool_dispatch[fn_name](**fn_args)
        if hasattr(result, "model_dump"):
            return result.model_dump()
        if isinstance(result, list):
            return [
                item.model_dump() if hasattr(item, "model_dump") else item for item in result
            ]
        if result is None:
            return {"result": "No data found."}
        return result
    except Exception as exc:
        return {"error": str(exc)}


async def _chat_completion(
    messages: list[dict[str, str]],
    *,
    temperature: float,
    max_tokens: int,
) -> tuple[str, dict[str, int]]:
    api_key = get_api_key()
    if not api_key:
        raise RuntimeError(
            "Missing Hugging Face token. Set HF_TOKEN in .env "
            "(create one at https://huggingface.co/settings/tokens)."
        )

    async with httpx.AsyncClient(timeout=120.0) as client:
        last_error = ""
        for attempt in range(3):
            response = await client.post(
                HF_CHAT_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": get_model(),
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            if response.is_success:
                data = response.json()
                break
            last_error = response.text
            try:
                last_error = response.json().get("error", {}).get("message", last_error)
            except Exception:
                pass
            if response.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(
                    f"Hugging Face API error ({response.status_code}): {last_error}"
                )
            await asyncio.sleep(1.5 * (attempt + 1))
        else:
            raise RuntimeError(f"Hugging Face API error: {last_error}")

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Hugging Face returned no choices.")

    content = choices[0].get("message", {}).get("content", "") or ""
    return content.strip(), _usage_from_response(data)


async def generate_text(
    *,
    system_prompt: str,
    user_message: str,
    history: list[dict[str, str]] | None = None,
    temperature: float = 0.0,
    max_output_tokens: int = 1024,
) -> tuple[str, dict[str, int]]:
    messages = [{"role": "system", "content": system_prompt}]
    messages.extend(_history_to_messages(history, user_message))
    return await _chat_completion(
        messages,
        temperature=temperature,
        max_tokens=max_output_tokens,
    )


async def run_with_tools(
    *,
    system_prompt: str,
    user_message: str,
    history: list[dict[str, str]] | None = None,
    tools_schema: list[dict],
    tool_dispatch: dict[str, Callable[..., Awaitable[Any]]],
    conversation_id: str,
    customer_id: int,
    temperature: float = 0.3,
    max_output_tokens: int = 1024,
    get_param_names: Callable[[Callable], list[str]],
) -> tuple[str, list[str], dict[str, int]]:
    tool_prompt = _tools_prompt(tools_schema) if tools_schema else ""
    messages: list[dict[str, str]] = [
        {"role": "system", "content": f"{system_prompt}{tool_prompt}"}
    ]
    messages.extend(_history_to_messages(history, user_message))

    tools_used: list[str] = []
    token_usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    reply = ""
    partial_reply = ""  # Text found alongside tool calls in mixed responses

    for _round in range(MAX_TOOL_ROUNDS):
        raw, usage = await _chat_completion(
            messages,
            temperature=temperature,
            max_tokens=max_output_tokens,
        )
        token_usage = _merge_usage(token_usage, usage)
        parsed = _parse_agent_response(raw)
        fn_name, fn_args = _extract_tool_call(parsed)

        if fn_name and tools_schema:
            # Capture surrounding text from mixed responses
            surrounding = parsed.pop("_surrounding_text", "")
            if surrounding:
                partial_reply = surrounding

            tools_used.append(str(fn_name))
            messages.append({"role": "assistant", "content": raw})
            payload = await _execute_tool_call(
                fn_name=fn_name,
                fn_args=fn_args,
                tool_dispatch=tool_dispatch,
                conversation_id=conversation_id,
                customer_id=customer_id,
                get_param_names=get_param_names,
            )
            messages.append(
                {
                    "role": "user",
                    "content": f"Tool result for {fn_name}: {json.dumps(payload, default=str)}",
                }
            )
            continue

        candidate = str(parsed.get("content") or parsed.get("reply") or raw).strip()
        nested = _parse_agent_response(candidate)
        nested_name, nested_args = _extract_tool_call(nested)
        if nested_name and tools_schema:
            surrounding = nested.pop("_surrounding_text", "")
            if surrounding:
                partial_reply = surrounding

            tools_used.append(str(nested_name))
            messages.append({"role": "assistant", "content": candidate})
            payload = await _execute_tool_call(
                fn_name=nested_name,
                fn_args=nested_args,
                tool_dispatch=tool_dispatch,
                conversation_id=conversation_id,
                customer_id=customer_id,
                get_param_names=get_param_names,
            )
            messages.append(
                {
                    "role": "user",
                    "content": f"Tool result for {nested_name}: {json.dumps(payload, default=str)}",
                }
            )
            continue

        reply = _unwrap_reply(candidate)
        break
    else:
        # Loop exhausted — prefer partial text reply over generic error
        reply = partial_reply or (
            "I apologize, but I'm having difficulty processing your request. "
            "Let me connect you with a human agent."
        )

    # Final sanitization — strip any residual tool-call JSON from the reply
    reply = _sanitize_reply(reply)

    # If sanitization emptied the reply, use partial or fallback
    if not reply.strip():
        reply = partial_reply or (
            "I apologize, but I'm having difficulty processing your request. "
            "Let me connect you with a human agent."
        )

    return reply, tools_used, token_usage
