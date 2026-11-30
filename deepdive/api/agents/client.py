
from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

from api.config import settings


def create_project_client() -> AIProjectClient:
    return AIProjectClient(
        endpoint=settings.project_endpoint,
        credential=DefaultAzureCredential(),
    )
