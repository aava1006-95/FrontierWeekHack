
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


InstructionalSkill = Literal[
    "vocabulary",
    "sentence_comprehension",
    "inferential_comprehension",
    "evidence_organization",
]


InstructionalOperation = Literal[
    "interpret_word_meaning",
    "interpret_sentence_relationship",
    "draw_supported_inference",
    "connect_claim_and_evidence",
]


SupportStrategy = Literal[
    "contextual_word_example",
    "sentence_relationship_breakdown",
    "guided_reasoning",
    "claim_evidence_mapping",
]


class InstructionalContract(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    contract_version: Literal[
        "instruction_v1"
    ] = "instruction_v1"

    skill: InstructionalSkill

    operation: InstructionalOperation

    support_strategy: SupportStrategy

    learning_goal: str = Field(
        min_length=10,
        max_length=500,
    )

    required_activity_features: tuple[str, ...] = Field(
        min_length=1,
        max_length=10,
    )

    prohibited_activity_features: tuple[str, ...] = Field(
        min_length=1,
        max_length=10,
    )

    observation_boundary: str = Field(
        min_length=10,
        max_length=500,
    )
