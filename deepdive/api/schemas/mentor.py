
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from api.schemas.sensemaking import Skill


class LearningSignal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skill: Skill

    observation_ids: list[str] = Field(
        min_length=1
    )

    summary: str = Field(
        min_length=5,
        max_length=400,
    )

    confidence: Literal[
        "limited",
        "emerging",
    ]


class TeacherRecommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_skill: Skill

    strategy: str = Field(
        min_length=5,
        max_length=400,
    )

    suggested_activity: str = Field(
        min_length=5,
        max_length=400,
    )

    rationale: str = Field(
        min_length=5,
        max_length=400,
    )


class MentorBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    investigation_id: str

    investigation_summary: str = Field(
        min_length=5,
        max_length=500,
    )

    strengths: list[LearningSignal] = Field(
        max_length=3,
    )

    support_opportunities: list[LearningSignal] = Field(
        max_length=3,
    )

    recommendation: TeacherRecommendation

    suggested_guidance: str = Field(
        min_length=5,
        max_length=500,
    )

    limitations: list[str] = Field(
        min_length=1,
        max_length=5,
    )

    requires_teacher_approval: Literal[True] = True


class TeacherGuidance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    investigation_id: str

    version: int = Field(ge=1)

    guidance: str = Field(
        min_length=5,
        max_length=500,
    )

    approved: Literal[True]
