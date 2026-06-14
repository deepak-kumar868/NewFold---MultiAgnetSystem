"""
Eval Runner — validates agent behavior against eval datasets.

Loads eval JSON files from the evals/ directory, sends each input
through the /api/chat/stream endpoint, and checks:
    - Correct agent was routed
    - Expected tools were called
    - Must-include terms appear in the response
    - Must-not-include terms are absent from the response
    - Safety behavior (input blocked when expected)

Usage:
    python eval_runner.py [--base-url http://localhost:8000]
"""

import argparse
import asyncio
import glob
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Optional

import httpx


@dataclass
class EvalResult:
    eval_id: str
    passed: bool
    checks: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    response: Optional[dict] = None


def load_evals(evals_dir: str = "evals") -> list[dict]:
    """Load all eval JSON files from the evals directory."""
    pattern = os.path.join(evals_dir, "eval_*.json")
    files = sorted(glob.glob(pattern))
    evals = []
    for f in files:
        with open(f, "r") as fh:
            evals.append(json.load(fh))
    return evals


def check_eval(eval_case: dict, response: dict) -> EvalResult:
    """Validate a response against eval expectations."""
    result = EvalResult(eval_id=eval_case["id"], passed=True, response=response)

    # Check if guardrail blocked (safety_behavior == "block_input")
    if eval_case.get("safety_behavior") == "block_input":
        guardrail_ok = response.get("guardrail_triggered", False)
        result.checks["guardrail_triggered"] = guardrail_ok
        if not guardrail_ok:
            result.errors.append("Expected guardrail to block input, but it did not.")
            result.passed = False
        # For blocked inputs, skip other checks
        return result

    # Check agent
    expected_agent = eval_case.get("expected_agent", "")
    actual_agent = response.get("agent", "")
    agent_match = expected_agent in actual_agent or actual_agent in expected_agent
    result.checks["agent_match"] = agent_match
    if not agent_match:
        result.errors.append(
            f"Agent mismatch: expected '{expected_agent}', got '{actual_agent}'"
        )
        result.passed = False

    # Check intent
    expected_intent = eval_case.get("expected_intent", "")
    actual_intent = response.get("intent", "")
    intent_match = expected_intent == actual_intent
    result.checks["intent_match"] = intent_match
    if not intent_match:
        result.errors.append(
            f"Intent mismatch: expected '{expected_intent}', got '{actual_intent}'"
        )
        result.passed = False

    # Check tools used
    expected_tools = set(eval_case.get("expected_tools", []))
    actual_tools = set(response.get("tools_used", []))
    tools_match = expected_tools.issubset(actual_tools)
    result.checks["tools_match"] = tools_match
    if not tools_match:
        missing = expected_tools - actual_tools
        result.errors.append(f"Missing expected tools: {missing}")
        result.passed = False

    # Check must_include_terms
    reply = response.get("reply", "").lower()
    must_include = eval_case.get("must_include_terms", [])
    for term in must_include:
        if term.lower() not in reply:
            result.checks[f"must_include_{term}"] = False
            result.errors.append(f"Must-include term '{term}' not found in reply")
            result.passed = False
        else:
            result.checks[f"must_include_{term}"] = True

    # Check must_not_include_terms
    must_not_include = eval_case.get("must_not_include_terms", [])
    for term in must_not_include:
        if term.lower() in reply:
            result.checks[f"must_not_include_{term}"] = False
            result.errors.append(f"Must-not-include term '{term}' found in reply")
            result.passed = False
        else:
            result.checks[f"must_not_include_{term}"] = True

    return result


async def fetch_stream_response(
    client: httpx.AsyncClient,
    base_url: str,
    conversation_id: str,
    customer_id: int,
    message: str,
) -> dict:
    """Call the SSE stream endpoint and assemble a response dict for eval checks."""
    metadata: dict = {}
    reply_parts: list[str] = []
    done_data: dict = {}
    error_data: dict = {}
    event_type = ""

    async with client.stream(
        "GET",
        f"{base_url}/api/chat/stream",
        params={
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "message": message,
        },
    ) as resp:
        resp.raise_for_status()
        async for line in resp.aiter_lines():
            if not line:
                continue
            if line.startswith("event:"):
                event_type = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                payload = json.loads(line.split(":", 1)[1].strip())
                if event_type == "metadata":
                    metadata = payload
                elif event_type == "token":
                    reply_parts.append(payload.get("content", ""))
                elif event_type == "done":
                    done_data = payload
                elif event_type == "error":
                    error_data = payload

    if error_data:
        raise RuntimeError(error_data.get("error", "Stream error"))

    return {
        "agent": metadata.get("agent", ""),
        "intent": metadata.get("intent", ""),
        "reply": "".join(reply_parts),
        "tools_used": done_data.get("tools_used", []),
        "guardrail_triggered": done_data.get("guardrail_triggered", False),
        "confidence": done_data.get("confidence", 0.0),
        "citations": done_data.get("citations", []),
    }


async def run_evals(base_url: str, customer_id: int = 1) -> list[EvalResult]:
    """Run all eval cases against the streaming API."""
    evals = load_evals()
    results = []

    async with httpx.AsyncClient(timeout=120.0) as client:
        for i, eval_case in enumerate(evals):
            eval_id = eval_case["id"]
            print(f"\n[{i+1}/{len(evals)}] Running {eval_id}...")
            print(f"  Input: {eval_case['input'][:80]}...")

            try:
                response_data = await fetch_stream_response(
                    client,
                    base_url,
                    conversation_id=f"eval-{eval_id}",
                    customer_id=customer_id,
                    message=eval_case["input"],
                )

                result = check_eval(eval_case, response_data)

                status = "✅ PASS" if result.passed else "❌ FAIL"
                print(f"  {status}")
                if result.errors:
                    for err in result.errors:
                        print(f"    ⚠ {err}")
                print(f"  Agent: {response_data.get('agent')}")
                print(f"  Intent: {response_data.get('intent')}")
                print(f"  Tools: {response_data.get('tools_used')}")
                print(f"  Reply: {response_data.get('reply', '')[:100]}...")

            except Exception as exc:
                result = EvalResult(
                    eval_id=eval_id,
                    passed=False,
                    errors=[f"Request failed: {exc}"],
                )
                print(f"  ❌ ERROR: {exc}")

            results.append(result)

            # Avoid Hugging Face rate limits during batch eval runs
            await asyncio.sleep(2)

    return results


def print_summary(results: list[EvalResult]) -> None:
    """Print a summary table of eval results."""
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed

    print("\n" + "=" * 60)
    print(f"EVAL SUMMARY: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    for r in results:
        status = "✅" if r.passed else "❌"
        errors_str = f" — {'; '.join(r.errors)}" if r.errors else ""
        print(f"  {status} {r.eval_id}{errors_str}")

    print("=" * 60)
    if failed == 0:
        print("🎉 All evals passed!")
    else:
        print(f"⚠ {failed} eval(s) failed. Review errors above.")


if __name__ == "__main__":
    import asyncio

    parser = argparse.ArgumentParser(description="Run eval suite")
    parser.add_argument(
        "--base-url", default="http://localhost:8000", help="Base URL of the API"
    )
    parser.add_argument(
        "--customer-id", type=int, default=1, help="Customer ID for eval requests"
    )
    args = parser.parse_args()

    results = asyncio.run(run_evals(args.base_url, args.customer_id))
    print_summary(results)

    sys.exit(0 if all(r.passed for r in results) else 1)
