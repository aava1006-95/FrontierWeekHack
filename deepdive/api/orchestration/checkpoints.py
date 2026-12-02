
import inspect
import os
import re

from pathlib import Path

from pydantic import BaseModel

from agent_framework import FileCheckpointStorage

from api.storage.database import (
    get_database_path,
)

from api.orchestration import state

from api.orchestration import interaction_requests

from api.schemas import (
    curiosity,
    research,
    sensemaking,
    planning,
    instruction,
    probe,
    activity_design,
    reflection,
    mentor,
)


TRUSTED_MODEL_MODULES = (
    state,
    curiosity,
    research,
    sensemaking,
    planning,
    instruction,
    probe,
    activity_design,
    reflection,
    mentor,
)


TRUSTED_REQUEST_TYPES = (
    interaction_requests.QuestionSelectionRequest,
    interaction_requests.PredictionSelectionRequest,
    interaction_requests.ActivityInteractionRequest,
    interaction_requests.ActivityInteractionResponse,
    interaction_requests.ReflectionInteractionRequest,
    interaction_requests.ContinuationInteractionRequest,
    interaction_requests.TeacherReviewRequest,
    interaction_requests.TeacherReviewResponse,
)


def checkpoint_type_name(cls) -> str:

    return (
        f"{cls.__module__}:"
        f"{cls.__qualname__}"
    )


def get_allowed_checkpoint_types() -> list[str]:
    """
    Allow application-defined Pydantic models
    from explicitly trusted schema modules and
    explicitly listed interaction dataclasses.
    """

    allowed = set()

    for module in TRUSTED_MODEL_MODULES:

        for _, cls in inspect.getmembers(
            module,
            inspect.isclass,
        ):

            if cls.__module__ != module.__name__:

                continue

            if issubclass(cls, BaseModel):

                allowed.add(
                    checkpoint_type_name(cls)
                )

    for cls in TRUSTED_REQUEST_TYPES:

        allowed.add(
            checkpoint_type_name(cls)
        )

    return sorted(allowed)


def get_checkpoint_root() -> Path:

    configured_path = os.environ.get(
        "DEEPDIVE_CHECKPOINT_DIR"
    )

    if configured_path:

        return Path(
            configured_path
        ).expanduser().resolve()

    return (
        get_database_path().parent
        / "checkpoints"
    )


def validate_investigation_id(
    investigation_id: str,
):

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}",

        investigation_id,
    ):

        raise ValueError(
            "Invalid checkpoint investigation ID"
        )


def create_checkpoint_storage(
    *,
    investigation_id: str,
    checkpoint_root=None,
) -> FileCheckpointStorage:

    validate_investigation_id(
        investigation_id
    )

    root = (
        Path(
            checkpoint_root
        ).expanduser().resolve()

        if checkpoint_root is not None

        else get_checkpoint_root()
    )

    root.mkdir(
        mode=0o700,

        parents=True,

        exist_ok=True,
    )

    directory = (
        root / investigation_id
    ).resolve()

    if directory.parent != root:

        raise ValueError(
            "Checkpoint directory escapes storage root"
        )

    directory.mkdir(
        mode=0o700,

        exist_ok=True,
    )

    return FileCheckpointStorage(
        str(directory),

        allowed_checkpoint_types=(
            get_allowed_checkpoint_types()
        ),
    )
