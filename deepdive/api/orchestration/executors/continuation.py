
import asyncio

from copy import deepcopy

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.agents.curiosity import (
    generate_questions,
)

from api.planning.continuation import (
    build_continuation_context,
)

from api.planning.question_validation import (
    normalize_question,
    validate_question_choices,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.state_updates import (
    append_execution_trace,
)


def prepare_continuation_context(
    state: InvestigationState,
):

    context = deepcopy(
        state.exploration_context
    )

    # The existing continuation builder expects
    # these sections to be present.

    context.setdefault(
        "curiosity",
        {},
    )

    context.setdefault(
        "generation_preferences",
        {},
    )

    context.setdefault(
        "interpretation_constraints",
        [],
    )

    return build_continuation_context(
        exploration_context=context,

        current_question=(
            state.question.question
        ),

        evidence=state.evidence,

        reflection=state.prediction_reflection,
    )


async def execute_continuation(
    state: InvestigationState,
    *,
    question_generator=None,
) -> InvestigationState:

    if state.is_terminal:

        raise ValueError(
            "Investigation is terminal"
        )

    if state.stage != "awaiting_continuation":

        raise ValueError(
            "Investigation is not awaiting continuation"
        )

    if state.prediction_reflection is None:

        raise ValueError(
            "Continuation requires reflection"
        )

    if state.question is None:

        raise ValueError(
            "Continuation requires selected question"
        )

    if (
        state.evidence is None
        or state.evidence.status == "blocked"
        or not state.evidence.cards
    ):

        raise ValueError(
            "Continuation requires available evidence"
        )

    if state.continuation is not None:

        raise ValueError(
            "Continuation already generated"
        )

    context = prepare_continuation_context(
        state
    )

    generator = (
        question_generator

        if question_generator is not None

        else generate_questions
    )

    suggestions = []

    generation_status = "available"

    try:

        result = await asyncio.to_thread(
            generator,

            passage=state.passage,

            objective=state.curriculum_objective,

            passage_id=state.passage_id,

            objective_id=state.objective_id,

            exploration_context=context,
        )

        validated = validate_question_choices(
            result,

            passage_id=state.passage_id,

            objective_id=state.objective_id,

            exploration_context=context,
        )

    except RuntimeError:

        # Continuation is optional. A hosted
        # agent failure must not erase learning.

        generation_status = "unavailable"

    else:

        current = normalize_question(
            state.question.question
        )

        seen = set()

        for question in validated.questions:

            content = question.question.strip()

            normalized = normalize_question(
                content
            )

            if (
                not normalized

                or normalized == current

                or normalized in seen

                or not content.endswith("?")
            ):

                continue

            seen.add(normalized)

            suggestions.append({
                "id": f"continuation_{len(suggestions) + 1}",

                "question": content,

                "origin": "ai_suggested",
            })

            if len(suggestions) >= 3:

                break

        if not suggestions:

            generation_status = "no_suggestions"

    return append_execution_trace(
        state,

        "curiosity_continuation",

        continuation_context=context,

        continuation={
            "generation_status": generation_status,

            "suggestions": suggestions,

            "selected_followup": None,

            "student_decision": None,
        },
    )


class ContinuationExecutor(Executor):

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        updated = await execute_continuation(
            state
        )

        await ctx.send_message(updated)
