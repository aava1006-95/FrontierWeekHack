"""Invoke the four existing Foundry prompt agents without modifying them."""
import asyncio
import json
import logging
import os

AGENTS = {
    "curiosity": "deepdive-connection-curiosity",
    "discovery": "deepdive-connection-discovery",
    "student_partner": "deepdive-connection-student-partner",
    "teacher_partner": "deepdive-connection-teacher-partner",
}
log = logging.getLogger(__name__)


def parse_response(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```") and raw.endswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result


def _invoke(role: str, payload: dict) -> dict:
    from api.agents.client import create_project_client

    with create_project_client() as project:
        with project.get_openai_client(agent_name=AGENTS[role]) as client:
            request = dict(payload)
            for attempt in range(1, 4):
                response = client.responses.create(input=json.dumps(request))
                if response.status != "completed":
                    raise RuntimeError(f"{role}: response status {response.status}; id={response.id}")
                raw = response.output_text or ""
                try:
                    result = parse_response(raw)
                except ValueError as exc:
                    log.warning("Invalid JSON role=%s mode=%s attempt=%s response_id=%s error=%s",
                                role, payload.get("mode", "-"), attempt, response.id, exc)
                    if payload.get("synthetic") is True and os.getenv("DEEPDIVE_DEBUG_JSON") == "1":
                        log.warning("Synthetic raw output: %r", raw)
                    if attempt == 3:
                        raise RuntimeError(
                            f"{role}: invalid JSON after 3 attempts; last response_id={response.id}. "
                            "For synthetic data only, set DEEPDIVE_DEBUG_JSON=1 to inspect output."
                        ) from exc
                    request = {**payload, "response_format_requirement":
                               "Return exactly one valid JSON object. Use double-quoted strings and keys, "
                               "JSON true/false/null, no comments, trailing commas, placeholders or markdown. "
                               "Preserve the requested schema and all original educational constraints. "
                               "The previous response failed JSON parsing; regenerate the complete object."}
                    continue
                if payload.get("synthetic") is True:
                    result["synthetic"] = True
                log.info("Foundry completed role=%s mode=%s response_id=%s",
                         role, payload.get("mode", "-"), response.id)
                return result


async def invoke(role: str, payload: dict) -> dict:
    return await asyncio.to_thread(_invoke, role, payload)
