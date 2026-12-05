"""V2 adapter: preserve V1 and collect privacy-minimized local trace events."""
import asyncio
import json
import time
import logging
from uuid import uuid4
from pathlib import Path
from competition.foundry import create_with_backoff, parse_response

AGENTS = {role: "deepdive-v2-" + role.replace("_", "-")
          for role in ("curiosity", "discovery", "student_partner", "teacher_partner")}


def _invoke(role, payload, trace_id, trace_path):
    from api.agents.client import create_project_client
    request = dict(payload)
    with create_project_client() as project:
        with project.get_openai_client(agent_name=AGENTS[role]) as client:
            for attempt in range(1, 4):
                started = time.monotonic()
                event = {"trace_id": trace_id, "span_id": uuid4().hex,
                         "agent": role, "mode": payload.get("mode"), "attempt": attempt}
                try:
                    response = create_with_backoff(client, request)
                    event["response_id"] = response.id
                    usage = getattr(response, "usage", None)
                    for field in ("input_tokens", "output_tokens", "total_tokens"):
                        event[field] = getattr(usage, field, None)
                    if response.status != "completed":
                        raise RuntimeError("Agent response not completed")
                    result = parse_response(response.output_text or "")
                    result["synthetic"] = True
                    event["status"] = "ok"
                    return result
                except ValueError:
                    event["status"] = "invalid_json"
                    if attempt == 3:
                        raise
                    request = {**payload, "validation_feedback": "Return exactly one valid JSON object following the requested contract."}
                except Exception as exc:
                    event.update(status="error", error_type=type(exc).__name__)
                    raise
                finally:
                    event["duration_ms"] = round((time.monotonic() - started) * 1000)
                    with Path(trace_path).open("a", encoding="utf-8") as handle:
                        handle.write(json.dumps(event) + "\n")
                    logging.info("V2 %s %s %s %sms", role, payload.get("mode"),
                                 event.get("status"), event["duration_ms"])


async def invoke(role, payload, trace_id, trace_path):
    return await asyncio.to_thread(_invoke, role, payload, trace_id, trace_path)
