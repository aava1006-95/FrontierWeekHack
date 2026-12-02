
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from api.schemas.curiosity import (
    CuriosityOutput,
    QuestionOption,
)

from api.schemas.research import EvidencePack

from api.schemas.planning import LearningPlan

from api.schemas.probe import ProbePlan

from api.schemas.sensemaking import (
    ActivitySpec,
    ActivitySubmission,
    SensemakingResult,
)

from api.schemas.reflection import (
    PredictionReflection,
)

from api.schemas.mentor import MentorBrief


WorkflowStage = Literal[
    "initialized",
    "prepared",
    "awaiting_question",
    "awaiting_prediction",
    "researching",
    "learning",
    "awaiting_activity_response",
    "awaiting_reflection",
    "awaiting_continuation",
    "mentoring",
    "awaiting_teacher_review",
    "completed",
    "blocked",
    "incomplete",
]


TerminalStatus = Literal[
    "completed",
    "blocked",
    "incomplete",
]


class LearningEvent(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    probe_plan: ProbePlan

    activity: ActivitySpec

    submission: ActivitySubmission

    assessment: SensemakingResult

    @model_validator(mode="after")
    def validate_event(self):

        observation = self.assessment.observation

        if (
            self.activity.id
            != self.submission.activity_id
        ):

            raise ValueError(
                "Submission activity mismatch"
            )

        if (
            self.activity.id
            != observation.activity_id
        ):

            raise ValueError(
                "Observation activity mismatch"
            )

        if (
            self.activity.skill
            != observation.skill
        ):

            raise ValueError(
                "Observation skill mismatch"
            )

        if (
            self.activity.skill
            != self.probe_plan.target_skill
        ):

            raise ValueError(
                "Probe skill mismatch"
            )

        if (
            self.activity.support_mode
            != self.probe_plan.support_mode
        ):

            raise ValueError(
                "Probe support mode mismatch"
            )

        allowed_options = {
            option.id
            for option in self.activity.options
        }

        if (
            self.submission.selected_option_id
            not in allowed_options
        ):

            raise ValueError(
                "Unknown selected option"
            )

        if (
            observation.hint_used
            and not self.probe_plan.allows_hint
        ):

            raise ValueError(
                "Probe does not permit hints"
            )

        return self


class InvestigationState(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
    )

    state_version: Literal[
        "orchestration_v1"
    ] = "orchestration_v1"

    investigation_id: str = Field(
        min_length=1,
    )

    student_id: str = Field(
        min_length=1,
    )

    classroom_id: str | None = None

    teacher_id: str | None = None

    passage_id: str = Field(
        min_length=1,
    )

    passage: str = Field(
        min_length=1,
    )

    objective_id: str = Field(
        min_length=1,
    )

    curriculum_objective: str = Field(
        min_length=5,
        max_length=500,
    )

    stage: WorkflowStage = "initialized"

    terminal_status: TerminalStatus | None = None

    stop_reason: str | None = None

    # Persistent memory loaded before exploration.

    learning_memory_before: dict = Field(
        default_factory=dict,
    )

    instructional_memory_before: dict = Field(
        default_factory=dict,
    )

    exploration_context: dict = Field(
        default_factory=dict,
    )

    learning_plan: LearningPlan | None = None

    # Curiosity.

    question_choices: CuriosityOutput | None = None

    question: QuestionOption | None = None

    prediction: str | None = Field(
        default=None,
        max_length=500,
    )

    # Research.

    evidence: EvidencePack | None = None

    research_gap_context: dict = Field(
        default_factory=dict,
    )

    # Adaptive learning.

    active_probe: ProbePlan | None = None

    pending_activity: ActivitySpec | None = None
    pending_hint_used: bool = False

    learning_events: list[LearningEvent] = Field(
        default_factory=list,
        max_length=3,
    )

    # Reflection and continuation.

    prediction_reflection: (
        PredictionReflection | None
    ) = None

    continuation_context: dict | None = None
    continuation: dict | None = None

    # Updated learning memory.

    learning_memory_after: dict | None = None

    instructional_memory_after: dict | None = None

    # Mentor and teacher review.

    mentor_brief: MentorBrief | None = None

    teacher_review_decision: Literal[
        "approved",
        "edited",
        "rejected",
    ] | None = None
    accepted_guidance: str | None = Field(
    default=None,
    min_length=5,
    max_length=500,
)
    # Execution diagnostics.

    execution_trace: list[str] = Field(
        default_factory=list,
    )

    @property
    def completed_activities(self):

        return len(self.learning_events)

    @property
    def is_terminal(self):

        return self.terminal_status is not None

    @model_validator(mode="after")
    def validate_state(self):

        terminal_stages = {
            "completed",
            "blocked",
            "incomplete",
        }

        if self.stage in terminal_stages:

            if self.terminal_status != self.stage:

                raise ValueError(
                    "Terminal stage and status mismatch"
                )

            if not self.stop_reason:

                raise ValueError(
                    "Terminal state requires stop reason"
                )

        elif self.terminal_status is not None:

            raise ValueError(
                "Active state cannot be terminal"
            )

        if self.question is not None:

            if (
                self.question.passage_id
                != self.passage_id
            ):

                raise ValueError(
                    "Question passage mismatch"
                )

            if (
                self.question.objective_id
                != self.objective_id
            ):

                raise ValueError(
                    "Question objective mismatch"
                )

        if (
            self.prediction is not None
            and self.question is None
        ):

            raise ValueError(
                "Prediction requires selected question"
            )

        if self.prediction is not None:

            if not self.prediction.strip():

                raise ValueError(
                    "Prediction cannot be blank"
                )

        if self.evidence is not None:

            if self.question is None:

                raise ValueError(
                    "Evidence requires selected question"
                )

            if self.prediction is None:

                raise ValueError(
                    "Evidence requires prediction"
                )

            if (
                self.evidence.question_id
                != self.question.id
            ):

                raise ValueError(
                    "Evidence question mismatch"
                )

        if self.active_probe is not None:

            if self.learning_plan is None:

                raise ValueError(
                    "Active probe requires learning plan"
                )

            if (
                self.active_probe.target_skill
                != self.learning_plan.target_skill
            ):

                raise ValueError(
                    "Active probe target mismatch"
                )

        if self.pending_activity is not None:

            if self.active_probe is None:

                raise ValueError(
                    "Pending activity requires active probe"
                )

            if (
                self.pending_activity.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Pending activity investigation mismatch"
                )

            if (
                self.pending_activity.skill
                != self.active_probe.target_skill
            ):

                raise ValueError(
                    "Pending activity skill mismatch"
                )

            if (
                self.pending_activity.support_mode
                != self.active_probe.support_mode
            ):

                raise ValueError(
                    "Pending activity support mismatch"
                )

        if self.pending_hint_used:

            if self.pending_activity is None:

                raise ValueError(
                    "Hint usage requires a pending activity"
                )

            if self.active_probe is None:

                raise ValueError(
                    "Hint usage requires an active probe"
                )

            if (
                not self.active_probe.allows_hint
                or self.pending_activity.hint is None
            ):

                raise ValueError(
                    "Pending activity does not allow hints"
                )        
        if self.learning_events:

            if self.learning_plan is None:

                raise ValueError(
                    "Learning events require learning plan"
                )

            if (
                self.evidence is None
                or self.evidence.status == "blocked"
                or not self.evidence.cards
            ):

                raise ValueError(
                    "Learning events require available evidence"
                )

            if (
                self.completed_activities
                > self.learning_plan.max_activities
            ):

                raise ValueError(
                    "Activity budget exceeded"
                )

        activity_ids = set()

        for event in self.learning_events:

            if (
                event.activity.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Learning event investigation mismatch"
                )

            if (
                event.activity.skill
                != self.learning_plan.target_skill
            ):

                raise ValueError(
                    "Learning event target mismatch"
                )

            if event.activity.id in activity_ids:

                raise ValueError(
                    "Duplicate completed activity"
                )

            activity_ids.add(
                event.activity.id
            )

        if self.pending_activity is not None:

            if self.pending_activity.id in activity_ids:

                raise ValueError(
                    "Pending activity already completed"
                )

        if self.prediction_reflection is not None:

            if (
                self.prediction_reflection.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Reflection investigation mismatch"
                )

            if (
                self.prediction_reflection.original_prediction
                != self.prediction
            ):

                raise ValueError(
                    "Reflection prediction mismatch"
                )

        if self.mentor_brief is not None:

            if not self.learning_events:

                raise ValueError(
                    "Mentor brief requires learning events"
                )

            if (
                self.mentor_brief.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Mentor investigation mismatch"
                )

        if self.teacher_review_decision is not None:

            if self.mentor_brief is None:

                raise ValueError(
                    "Teacher review requires Mentor brief"
                )
        if self.teacher_review_decision in {
            "approved",
            "edited",
        }:

            if (
                self.accepted_guidance is None

                or not 5 <= len(
                    self.accepted_guidance.strip()
                ) <= 500
            ):

                raise ValueError(
                    "Accepted review requires valid guidance"
                )

        elif self.accepted_guidance is not None:

            raise ValueError(
                "Guidance requires teacher acceptance"
            )

        if self.teacher_review_decision == "approved":

            if (
                self.accepted_guidance
                != self.mentor_brief.suggested_guidance
            ):

                raise ValueError(
                    "Unedited approval must preserve "
                    "original guidance"
                )

        if self.teacher_review_decision is not None:

            if self.stage != "completed":

                raise ValueError(
                    "Teacher decision requires completed state"
                )
        return self
