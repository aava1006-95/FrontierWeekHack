
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from api.schemas.sensemaking import Skill


SelectionReason = Literal[
    "unobserved_skill",
    "limited_observation_coverage",
]


class SkillObservationSummary(BaseModel):

    model_config = ConfigDict(extra="forbid")

    skill: Skill

    practice_responses: int = Field(ge=0)

    practice_answer_key_matches: int = Field(ge=0)

    independent_responses: int = Field(ge=0)

    independent_answer_key_matches: int = Field(ge=0)

    hints_used: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_counts(self):

        if (
            self.practice_answer_key_matches
            > self.practice_responses
        ):

            raise ValueError(
                "Practice matches exceed responses"
            )

        if (
            self.independent_answer_key_matches
            > self.independent_responses
        ):

            raise ValueError(
                "Independent matches exceed responses"
            )

        if self.hints_used > self.practice_responses:

            raise ValueError(
                "Hints exceed practice responses"
            )

        return self

    @property
    def total_observations(self):

        return (
            self.practice_responses
            + self.independent_responses
        )


class LearningPlan(BaseModel):

    model_config = ConfigDict(extra="forbid")

    policy_version: Literal[
        "coverage_v1"
    ] = "coverage_v1"

    curriculum_objective: str = Field(
        min_length=5,
        max_length=500,
    )

    eligible_skills: list[Skill] = Field(
        min_length=1,
        max_length=5,
    )

    target_skill: Skill

    selection_reason: SelectionReason

    selection_rationale: str = Field(
        min_length=5,
        max_length=500,
    )

    activity_goal: str = Field(
        min_length=5,
        max_length=500,
    )

    learning_evidence_needed: str = Field(
        min_length=5,
        max_length=500,
    )

    support_mode: Literal[
        "standard",
        "targeted",
    ] = "standard"

    target_history: SkillObservationSummary

    max_activities: int = Field(
        default=2,
        ge=1,
        le=3,
    )

    limitations: list[str] = Field(
        min_length=1,
        max_length=8,
    )

    @model_validator(mode="after")
    def validate_plan(self):

        if len(set(self.eligible_skills)) != len(
            self.eligible_skills
        ):

            raise ValueError(
                "Duplicate eligible skills"
            )

        if self.target_skill not in self.eligible_skills:

            raise ValueError(
                "Target skill is not curriculum eligible"
            )

        if self.target_history.skill != self.target_skill:

            raise ValueError(
                "Target history does not match target skill"
            )

        count = self.target_history.total_observations

        if (
            self.selection_reason == "unobserved_skill"
            and count != 0
        ):

            raise ValueError(
                "Unobserved skill contains observations"
            )

        if (
            self.selection_reason
            == "limited_observation_coverage"
            and count == 0
        ):

            raise ValueError(
                "Coverage reason requires observations"
            )

        return self
