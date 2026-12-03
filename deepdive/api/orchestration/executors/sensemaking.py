
import asyncio

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.agents.sensemaking import (
    generate_activity,
)

from api.planning.probe_planner import (
    build_initial_probe,
    select_next_probe,
)

from api.planning.probe_validation import (
    validate_probe_activity,
)

from api.storage.learning_memory import (
    build_history_context,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


def resolve_next_probe(
    state: InvestigationState,
):
    """Determine the next instructional probe."""

    if state.learning_plan is None:

        raise ValueError(
            "Sensemaking requires a learning plan"
        )

    if (
        state.completed_activities
        >= state.learning_plan.max_activities
    ):

        return None

    if not state.learning_events:

        return build_initial_probe(
            state.learning_plan
        )

    previous_event = state.learning_events[-1]

    return select_next_probe(
        previous_probe=previous_event.probe_plan,

        observation=(
            previous_event.assessment.observation
        ),

        completed_activities=(
            state.completed_activities
        ),

        max_activities=(
            state.learning_plan.max_activities
        ),
    )


def build_support_focus(
    state: InvestigationState,
    probe,
) -> str:
    """Build bounded instructional context."""

    plan = state.learning_plan

    if plan is None:

        raise ValueError(
            "Support focus requires a learning plan"
        )

    support_focus = (
        plan.activity_goal

        + "\n\n"

        + plan.learning_evidence_needed

        + "\n\n"

        + probe.activity_goal

        + "\n\n"

        + probe.observation_boundary
    )

    if state.learning_memory_before:

        support_focus += (
            "\n\nEarlier learning history:\n"

            + build_history_context(
                state.learning_memory_before,

                probe.target_skill,
            )
        )

    if (
        state.evidence is not None

        and state.evidence.status
        == "insufficient"
    ):

        support_focus += (
            "\n\nResearch limitations:\n"

            "Preserve unresolved research gaps. "

            "Do not require information that "
            "the research has not established. "

            "Continue practicing the specified "
            "literacy operation."
        )

    support_focus += (
        "\n\nInstructional constraints:\n"

        "Follow the supplied probe plan. "

        "Do not infer a learning difficulty "
        "from an individual response. "

        "Keep constructed examples separate "
        "from retrieved scientific discoveries."
    )

    return support_focus


async def execute_sensemaking(
    state: InvestigationState,
    *,
    activity_generator=None,
) -> InvestigationState:
    """Generate one validated instructional activity."""

    if state.is_terminal:

        raise ValueError(
            "Cannot execute Sensemaking "
            "for a terminal investigation"
        )

    if state.stage != "learning":

        raise ValueError(
            "Sensemaking requires learning state"
        )

    if state.question is None:

        raise ValueError(
            "Sensemaking requires a selected question"
        )

    if state.prediction is None:

        raise ValueError(
            "Sensemaking requires a prediction"
        )

    if state.learning_plan is None:

        raise ValueError(
            "Sensemaking requires a learning plan"
        )

    if (
        state.evidence is None

        or state.evidence.status == "blocked"

        or not state.evidence.cards
    ):

        raise ValueError(
            "Sensemaking requires available evidence"
        )

    if state.pending_activity is not None:

        raise ValueError(
            "An activity is already awaiting response"
        )

    probe = resolve_next_probe(state)

    if probe is None:

        raise ValueError(
            "No further instructional probe is required"
        )

    generator = (
        activity_generator

        if activity_generator is not None

        else generate_activity
    )

    previous_activities = [
        event.activity

        for event in state.learning_events
    ]

    previous_observations = [
        event.assessment.observation

        for event in state.learning_events
    ]

    support_focus = build_support_focus(
        state,
        probe,
    )

    print(
        "[FRAMEWORK] Sensemaking started"
    )

    print(
        "[PROBE] Stage:",
        probe.stage,
    )

    guidance = state.learning_memory_before.get('approved_guidance')
    guidance_kwargs = ({
        'guidance_version': guidance['version'],
        'teacher_guidance': guidance['guidance'],
    } if guidance else {})

    activity = await asyncio.to_thread(
        generator,

        investigation_id=(
            state.investigation_id
        ),

        passage=state.passage,

        passage_id=state.passage_id,

        question=state.question.question,

        prediction=state.prediction,

        evidence=state.evidence,

        target_skill=probe.target_skill,

        support_mode=probe.support_mode,

        previous_observations=(
            previous_observations
        ),

        previous_prompts=[
            item.prompt

            for item in previous_activities
        ],

        previous_activities=(
            previous_activities
        ),

        support_focus=support_focus,

        probe_plan=probe,
        **guidance_kwargs,
    )

    activity = validate_probe_activity(
        activity=activity,

        probe=probe,

        evidence=state.evidence,

        original_passage=state.passage,

        original_passage_id=(
            state.passage_id
        ),

        previous_activities=(
            previous_activities
        ),
    )

    if activity.guidance_version != (guidance['version'] if guidance else 0):
        raise ValueError('Activity guidance version mismatch')

    if (
        activity.investigation_id
        != state.investigation_id
    ):

        raise ValueError(
            "Activity investigation mismatch"
        )

    completed_ids = {
        event.activity.id

        for event in state.learning_events
    }

    if activity.id in completed_ids:

        raise ValueError(
            "Activity ID has already been used"
        )

    updated_state = append_execution_trace(
        state,

        "sensemaking",

        active_probe=probe,

        pending_activity=activity,

        pending_hint_used=False,


        stage="awaiting_activity_response",
    )

    print(
        "[FRAMEWORK] Sensemaking completed"
    )

    return updated_state


class SensemakingExecutor(Executor):

    @handler
    async def process(
        self,

        state: InvestigationState,

        ctx: WorkflowContext[
            InvestigationState
        ],

    ) -> None:

        updated_state = await execute_sensemaking(
            state
        )

        await ctx.send_message(
            updated_state
        )
