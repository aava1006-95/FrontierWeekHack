"""Invoke the four existing Foundry prompt agents without modifying them."""
import asyncio
import json
import logging

AGENTS = {
    "curiosity": "deepdive-connection-curiosity",
    "discovery": "deepdive-connection-discovery",
    "student_partner": "deepdive-connection-student-partner",
    "teacher_partner": "deepdive-connection-teacher-partner",
}
log = logging.getLogger(__name__)


def _invoke(role: str, payload: dict) -> dict:
    from api.agents.client import create_project_client

    with create_project_client() as project:
        with project.get_openai_client(agent_name=AGENTS[role]) as client:
            response = client.responses.create(input=json.dumps(payload))
            if response.status != "completed":
                raise RuntimeError(f"{role}: response status {response.status}")
            raw = response.output_text.strip()
            if raw.startswith("```") and raw.endswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError(f"{role}: expected JSON object")
            if payload.get("synthetic") is True:
                result["synthetic"] = True
            log.info("Foundry completed role=%s mode=%s response_id=%s",
                     role, payload.get("mode", "-"), response.id)
            return result


async def invoke(role: str, payload: dict) -> dict:
    return await asyncio.to_thread(_invoke, role, payload)
