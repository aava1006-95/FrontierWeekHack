
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from api.schemas.instruction import (
    InstructionalContract,
    InstructionalSkill,
    SupportStrategy,
)


ProbeStage = Literal[
    "initial_probe",
    "scaffolded_application",
    "transfer_check",
]


ProbeReason = Literal[
    "initial_learning_target",
    "incorrect_response",
    "uncertain_response",
    "hint_supported_response",
    "correct_without_hint",
]


class ProbePlan(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    policy_version: Literal[
        "probe_v1"
    ] = "probe_v1"

    target_skill: InstructionalSkill

    stage: ProbeStage

    selection_reason: ProbeReason

    previous_activity_id: str | None = None

    support_mode: Literal[
        "standard",
        "targeted",
        "independent",
    ]

    support_strategy: SupportStrategy | None = None

    instructional_contract: InstructionalContract

    activity_goal: str = Field(
        min_length=10,
        max_length=500,
    )

    requires_new_material: bool

    allows_hint: bool

    allows_learning_support: bool

    observation_boundary: str = Field(
        min_length=10,
        max_length=500,
    )

    @model_validator(mode="after")
    def validate_probe(self):

        if (
            self.instructional_contract.skill
            != self.target_skill
        ):

            raise ValueError(
                "Instructional contract does not "
                "match the target skill"
            )

        if self.stage == "initial_probe":

            if self.previous_activity_id is not None:

                raise ValueError(
                    "Initial probe cannot reference "
                    "a previous activity"
                )

            if (
                self.selection_reason
                != "initial_learning_target"
            ):

                raise ValueError(
                    "Invalid initial probe reason"
                )

            if self.support_mode != "standard":

                raise ValueError(
                    "Initial probe requires "
                    "standard support mode"
                )

            if self.support_strategy is not None:

                raise ValueError(
                    "Initial probe cannot declare "
                    "a targeted support strategy"
                )

        else:

            if not self.previous_activity_id:

                raise ValueError(
                    "Follow-up probe requires "
                    "a previous activity"
                )

            if not self.requires_new_material:

                raise ValueError(
                    "Follow-up probe requires "
                    "new application material"
                )

        if self.stage == "scaffolded_application":

            if self.selection_reason not in (
                "incorrect_response",
                "uncertain_response",
                "hint_supported_response",
            ):

                raise ValueError(
                    "Invalid scaffold selection reason"
                )

            if self.support_mode != "targeted":

                raise ValueError(
                    "Scaffold requires targeted support"
                )

            if (
                self.support_strategy
                != self.instructional_contract.support_strategy
            ):

                raise ValueError(
                    "Invalid scaffold support strategy"
                )

            if not self.allows_learning_support:

                raise ValueError(
                    "Scaffold must allow learning support"
                )

        if self.stage == "transfer_check":

            if (
                self.selection_reason
                != "correct_without_hint"
            ):

                raise ValueError(
                    "Invalid transfer selection reason"
                )

            if self.support_mode != "independent":

                raise ValueError(
                    "Transfer check requires "
                    "independent support mode"
                )

            if self.support_strategy is not None:

                raise ValueError(
                    "Transfer check cannot declare "
                    "a support strategy"
                )

            if self.allows_hint:

                raise ValueError(
                    "Transfer check cannot allow hints"
                )

            if self.allows_learning_support:

                raise ValueError(
                    "Transfer check cannot allow "
                    "additional learning support"
                )

        return self
