
from dataclasses import dataclass
from typing import Literal


@dataclass
class QuestionSelectionRequest:

    investigation_id: str

    options: list[dict]

    error: str | None = None


@dataclass
class PredictionSelectionRequest:

    investigation_id: str

    question: str

    options: list[dict]

    error: str | None = None


@dataclass
class ActivityInteractionRequest:

    investigation_id: str

    activity: dict

    error: str | None = None


@dataclass
class ActivityInteractionResponse:

    activity_id: str

    action: Literal[
        "request_hint",
        "submit_response",
    ]

    selected_option_id: str | None = None
@dataclass
class ReflectionInteractionRequest:

    investigation_id: str

    reflection: dict

    error: str | None = None


@dataclass
class ContinuationInteractionRequest:

    investigation_id: str

    continuation: dict

    error: str | None = None


@dataclass
class TeacherReviewRequest:

    investigation_id: str

    review: dict

    error: str | None = None


@dataclass
class TeacherReviewResponse:

    decision: Literal[
        "approved",
        "edited",
        "rejected",
    ]

    edited_guidance: str | None = None

