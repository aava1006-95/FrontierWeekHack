
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SourceReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_id: str
    title: str
    publisher: str
    url: str
    retrieved_at: str


class EvidenceCard(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str

    accessible_claim: str = Field(
        min_length=10,
        max_length=350,
    )

    source_id: str
    passage_id: str

    supporting_quote: str = Field(
        min_length=10,
        max_length=300,
    )

    support_type: Literal[
        "fact",
        "cause_effect",
        "comparison",
        "definition",
        "example",
    ]


class EvidencePack(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str

    status: Literal[
        "sufficient",
        "insufficient",
        "blocked",
    ]

    cards: list[EvidenceCard] = Field(
        max_length=4
    )

    sources: list[SourceReference]

    missing_context: list[str]
