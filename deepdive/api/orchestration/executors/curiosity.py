
import asyncio

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.agents.curiosity import (
    generate_questions,
)

from api.planning.question_validation import (
    validate_question_choices,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


async def execute_curiosity(
    state: InvestigationState,
    *,
    question_generator=None,
) -> InvestigationState:
    """Generate validated curiosity choices."""

    if state.is_terminal:

        raise ValueError(
            "Cannot execute Curiosity "
            "for a terminal investigation"
        )

    if state.stage != "prepared":

        raise ValueError(
            "Curiosity requires prepared state"
        )

    if state.learning_plan is None:

        raise ValueError(
            "Curiosity requires a learning plan"
        )

    if state.question_choices is not None:

        raise ValueError(
            "Curiosity choices already exist"
        )

    if (
        state.question is not None
        or state.prediction is not None
    ):

        raise ValueError(
            "Investigation already has "
            "a selected question or prediction"
        )

    generator = (
        question_generator
        if question_generator is not None
        else generate_questions
    )

    print("[FRAMEWORK] Curiosity started")

    result = await asyncio.to_thread(
        generator,

        passage=state.passage,

        objective=state.curriculum_objective,

        passage_id=state.passage_id,

        objective_id=state.objective_id,

        exploration_context=state.exploration_context,
    )

    validated_result = validate_question_choices(
        result,

        passage_id=state.passage_id,

        objective_id=state.objective_id,

        exploration_context=state.exploration_context,
    )

    updated_state = append_execution_trace(
        state,

        "curiosity",

        question_choices=validated_result,

        stage="awaiting_question",
    )

    print("[FRAMEWORK] Curiosity completed")

    return updated_state


class CuriosityExecutor(Executor):

    @handler
    async def process(
        self,

        state: InvestigationState,

        ctx: WorkflowContext[InvestigationState],

    ) -> None:

        updated_state = await execute_curiosity(
            state
        )

        await ctx.send_message(
            updated_state
        )
