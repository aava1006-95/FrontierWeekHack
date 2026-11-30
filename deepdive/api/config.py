
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BASE_DIR / ".env")


class Settings:
    def __init__(self):
        self.project_endpoint = os.getenv(
            "PROJECT_CONNECTION_STRING"
        )

        self.model_deployment = os.getenv(
            "MODEL_DEPLOYMENT_NAME", "gpt-5-mini"
        )

        if not self.project_endpoint:
            raise RuntimeError(
                "Missing PROJECT_CONNECTION_STRING. "
                "Run bash deepdive/setup.sh first."
            )


settings = Settings()
