
import os


# Provide test-only configuration before pytest
# imports modules that depend on api.config.

os.environ.setdefault(
    "PROJECT_CONNECTION_STRING",
    "https://example.invalid/api/projects/test-project",
)

os.environ.setdefault(
    "MODEL_DEPLOYMENT_NAME",
    "gpt-5-mini",
)
