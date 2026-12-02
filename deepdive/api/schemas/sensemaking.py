
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.schemas.activity_design import ActivityDesign


Skill = Literal[
    "vocabulary",
    "sentence_comprehension",
    "inferential_comprehension",
    "evidence_organization",
    "question_formulation",
]


NextAction = Literal[
    "scaffold_vocab",
    "scaffold_sentence",
    "fetch_context",
    "verify_claim",
    "retry_activity",
    "save_discovery",
    "explore_next",
    "request_teacher",
    "finish",
]


class ActivityOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    text: str = Field(min_length=1, max_length=250)


class ActivitySpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    investigation_id: str

    skill: Skill

    type: Literal[
        "select",
        "independent_exit",
    ]

    prompt: str = Field(
        min_length=5,
        max_length=400,
    )
    learning_support: str | None = Field(
        default=None,
        max_length=600,
    )
    design: ActivityDesign | None = None

    passage_ids: list[str]
    evidence_ids: list[str]

    options: list[ActivityOption] = Field(
        min_length=2,
        max_length=4,
    )

    answer_key: str

    feedback_by_option: dict[str, str]

    hint: str | None

    guidance_version: int = Field(ge=0)

    support_mode: Literal[
        "standard",
        "targeted",
        "independent",
    ]

    @model_validator(mode="after")
    def validate_activity(self):

        option_ids = [
            option.id for option in self.options
        ]

        if len(set(option_ids)) != len(option_ids):
            raise ValueError("Duplicate option IDs")

        if self.answer_key not in option_ids:
            raise ValueError("Invalid answer key")

        if set(self.feedback_by_option) != set(option_ids):
            raise ValueError("Invalid feedback references")

        if self.type == "independent_exit":

            if self.hint is not None:

                raise ValueError(
                    "Independent exit cannot contain hints"
                )

            if self.learning_support is not None:

                raise ValueError(
                    "Independent exit cannot contain "
                    "learning support"
                )

            if self.support_mode != "independent":

                raise ValueError(
                    "Invalid independent support mode"
                )

        elif self.support_mode == "independent":

            raise ValueError(
                "Independent support mode requires "
                "an independent exit activity"
            )
        return self


class ActivitySubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_id: str
    selected_option_id: str


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activity_id: str
    skill: Skill

    result: Literal[
        "correct",
        "incorrect",
        "uncertain",
    ]

    hint_used: bool

    first_attempt: bool

    support_hypothesis: str | None

    evidence_ids: list[str]


class SensemakingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation: Observation

    feedback: str

    next_action: NextAction
