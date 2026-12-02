
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from api.schemas.instruction import (
    InstructionalOperation,
)


MaterialOrigin = Literal[
    "research_based",
    "original_reading",
    "instructional_example",
]


class ActivityMaterial(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    text: str = Field(
        min_length=10,
        max_length=600,
    )

    origin: MaterialOrigin

    @model_validator(mode="after")
    def validate_material(self):

        if not self.text.strip():

            raise ValueError(
                "Activity material cannot be blank"
            )

        return self


class ActivityDesign(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    design_version: Literal[
        "activity_design_v1"
    ] = "activity_design_v1"

    operation: InstructionalOperation

    target_concept: str = Field(
        min_length=1,
        max_length=150,
    )

    material: ActivityMaterial

    target_word: str | None = Field(
        default=None,
        max_length=80,
    )

    relationship_type: Literal[
        "cause_effect",
        "contrast",
        "condition",
        "sequence",
        "comparison",
    ] | None = None

    claim_to_evaluate: str | None = Field(
        default=None,
        max_length=350,
    )

    answer_justification: str = Field(
        min_length=10,
        max_length=500,
    )

    @model_validator(mode="after")
    def validate_design(self):

        if not self.target_concept.strip():

            raise ValueError(
                "Target concept cannot be blank"
            )

        if not self.answer_justification.strip():

            raise ValueError(
                "Answer justification cannot be blank"
            )

        if self.operation == "interpret_word_meaning":

            if (
                not self.target_word
                or not self.target_word.strip()
            ):

                raise ValueError(
                    "Vocabulary design requires "
                    "a target word"
                )

        elif self.target_word is not None:

            raise ValueError(
                "Target word belongs to "
                "vocabulary activities"
            )

        if (
            self.operation
            == "interpret_sentence_relationship"
        ):

            if self.relationship_type is None:

                raise ValueError(
                    "Sentence design requires "
                    "a relationship type"
                )

        elif self.relationship_type is not None:

            raise ValueError(
                "Unexpected relationship type"
            )

        if (
            self.operation
            == "connect_claim_and_evidence"
        ):

            if (
                not self.claim_to_evaluate
                or not self.claim_to_evaluate.strip()
            ):

                raise ValueError(
                    "Evidence design requires "
                    "a claim to evaluate"
                )

        elif self.claim_to_evaluate is not None:

            raise ValueError(
                "Unexpected claim to evaluate"
            )

        return self
