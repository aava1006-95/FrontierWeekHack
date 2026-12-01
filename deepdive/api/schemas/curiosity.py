
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class QuestionOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str = Field(min_length=5, max_length=150)

    type: Literal[
        "cause_effect",
        "evidence",
        "comparison",
        "guided_builder",
    ]

    passage_id: str
    objective_id: str
    search_topics: list[str] = Field(
        min_length=1,
        max_length=3,
    )
    prediction_options: list[str] = Field(
        min_length=3,
        max_length=3,
    )


class CuriosityOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questions: list[QuestionOption] = Field(
        min_length=2,
        max_length=3,
    )


class ResearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    sanitized_query: str
    needed_context: str
    purpose: str
