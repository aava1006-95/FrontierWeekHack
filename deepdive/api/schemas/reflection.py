
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


ReflectionChoice = Literal[
    "thinking_unchanged",
    "thinking_changed",
    "needs_more_information",
    "still_unsure",
]


class PredictionReflection(BaseModel):

    model_config = ConfigDict(extra="forbid")

    investigation_id: str = Field(
        min_length=1,
    )

    original_prediction: str = Field(
        min_length=1,
        max_length=500,
    )

    reflection_choice: ReflectionChoice

    selected_evidence_id: str | None = None

    research_status: Literal[
        "sufficient",
        "insufficient",
        "blocked",
    ]

    research_gap_count: int = Field(
        ge=0,
    )

    reflection_origin: Literal[
        "student_self_report"
    ] = "student_self_report"

    scored: Literal[False] = False

    @model_validator(mode="after")
    def validate_reflection(self):

        if (
            self.research_status == "blocked"
            and self.selected_evidence_id is not None
        ):

            raise ValueError(
                "Blocked research cannot have "
                "selected evidence"
            )

        return self
