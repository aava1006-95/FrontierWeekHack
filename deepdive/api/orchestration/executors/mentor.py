
import asyncio

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.agents.mentor import (
    generate_mentor_brief,
)

from api.schemas.mentor import MentorBrief

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


def build_mentor_investigation(
    state: InvestigationState,
) -> dict:
    """Adapt structured state to the existing Mentor contract."""

    if state.question is None:

        raise ValueError(
            "Mentor requires selected question"
        )

    if state.prediction is None:

        raise ValueError(
            "Mentor requires original prediction"
        )

    if (
        state.evidence is None
        or state.evidence.status == "blocked"
        or not state.evidence.cards
    ):

        raise ValueError(
            "Mentor requires available evidence"
        )

    if not state.learning_events:

        raise ValueError(
            "Mentor requires learning observations"
        )

    if state.learning_plan is None:

        raise ValueError(
            "Mentor requires a learning plan"
        )

    if state.prediction_reflection is None:

        raise ValueError(
            "Mentor requires completed reflection"
        )

    if (
        state.continuation is None

        or state.continuation.get(
            "student_decision"
        ) not in {
            "continue_later",
            "finish_for_now",
        }
    ):

        raise ValueError(
            "Mentor requires continuation decision"
        )

    if not state.stop_reason:

        raise ValueError(
            "Mentor requires instructional stop reason"
        )

    return {
        "investigation_id": (
            state.investigation_id
        ),

        "question": state.question.model_dump(
            mode="json"
        ),

        "prediction": state.prediction,

        "evidence": state.evidence.model_dump(
            mode="json"
        ),

        "observations": [
            event.assessment.observation.model_dump(
                mode="json"
            )

            for event in state.learning_events
        ],

        "learning_events": [
            event.model_dump(
                mode="json"
            )

            for event in state.learning_events
        ],

        "learning_plan": (
            state.learning_plan.model_dump(
                mode="json"
            )
        ),

        "activity_planning": [
            {
                "activity_id": event.activity.id,

                "target_skill": (
                    event.probe_plan.target_skill
                ),

                "support_mode": (
                    event.probe_plan.support_mode
                ),

                "selection_reason": (
                    event.probe_plan.selection_reason
                ),

                "probe_plan": (
                    event.probe_plan.model_dump(
                        mode="json"
                    )
                ),
            }

            for event in state.learning_events
        ],

        "probe_policy": "probe_v1",

        "stop_reason": state.stop_reason,

        "next_action": "finish",

        "prediction_reflection": (
            state.prediction_reflection.model_dump(
                mode="json"
            )
        ),

        "research_gap_context": (
            state.research_gap_context
        ),

        "continuation": (
            state.continuation
        ),

        "learning_memory_before": (
            state.learning_memory_before
        ),

        "learning_memory_after": (
            state.learning_memory_after
            or {}
        ),

        "instructional_memory_before": (
            state.instructional_memory_before
        ),

        "instructional_memory_after": (
            state.instructional_memory_after
            or {}
        ),
    }


def validate_mentor_handoff(
    brief,
    *,
    state: InvestigationState,
) -> MentorBrief:
    """Validate the Mentor output at the workflow boundary."""

    brief = MentorBrief.model_validate(
        brief.model_dump(mode="json")

        if isinstance(brief, MentorBrief)

        else brief
    )

    if (
        brief.investigation_id
        != state.investigation_id
    ):

        raise ValueError(
            "Mentor investigation mismatch"
        )

    observation_lookup = {
        event.assessment.observation.activity_id:
        event.assessment.observation

        for event in state.learning_events
    }

    signals = [
        *brief.strengths,

        *brief.support_opportunities,
    ]

    for signal in signals:

        for observation_id in signal.observation_ids:

            observation = observation_lookup.get(
                observation_id
            )

            if observation is None:

                raise ValueError(
                    "Unknown Mentor observation ID"
                )

            if observation.skill != signal.skill:

                raise ValueError(
                    "Mentor observation skill mismatch"
                )

    return brief


async def execute_mentor(
    state: InvestigationState,
    *,
    brief_generator=None,
) -> InvestigationState:
    """Generate a recommendation requiring teacher review."""

    if state.is_terminal:

        raise ValueError(
            "Cannot execute Mentor "
            "for a terminal investigation"
        )

    if state.stage != "mentoring":

        raise ValueError(
            "Mentor requires mentoring state"
        )

    if state.mentor_brief is not None:

        raise ValueError(
            "Mentor brief already exists"
        )

    if state.teacher_review_decision is not None:

        raise ValueError(
            "Teacher review already exists"
        )

    investigation = build_mentor_investigation(
        state
    )

    generator = (
        brief_generator

        if brief_generator is not None

        else generate_mentor_brief
    )

    print(
        "[FRAMEWORK] Mentor started"
    )

    brief = await asyncio.to_thread(
        generator,

        investigation,
    )

    brief = validate_mentor_handoff(
        brief,

        state=state,
    )

    updated_state = append_execution_trace(
        state,

        "mentor",

        mentor_brief=brief,

        stage="awaiting_teacher_review",
    )

    print(
        "[FRAMEWORK] Mentor completed"
    )

    return updated_state


class MentorExecutor(Executor):

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        updated_state = await execute_mentor(
            state
        )

        await ctx.send_message(
            updated_state
        )
