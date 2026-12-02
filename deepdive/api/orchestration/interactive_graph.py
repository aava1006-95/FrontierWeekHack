from api.orchestration.executors.mentor import (
    MentorExecutor,
)

from api.orchestration.executors.teacher import (
    TeacherReviewExecutor,
)
from typing import Never

from agent_framework import (
    Executor,
    WorkflowBuilder,
    WorkflowContext,
    handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.adaptive_graph import (
    should_continue_learning,
    should_finish_segment,
    SegmentOutputExecutor,
)

from api.orchestration.executors.curiosity import (
    CuriosityExecutor,
)

from api.orchestration.executors.research import (
    ResearchExecutor,
)

from api.orchestration.executors.sensemaking import (
    SensemakingExecutor,
)

from api.orchestration.executors.student import (
    QuestionInteractionExecutor,
    PredictionInteractionExecutor,
    ActivityInteractionExecutor,
)

from api.orchestration.executors.reflection import (
    ReflectionInteractionExecutor,
    ContinuationInteractionExecutor,
)

from api.orchestration.executors.continuation import (
    ContinuationExecutor,
)


def should_reflect(
    state: InvestigationState,
) -> bool:

    return (
        not state.is_terminal

        and state.stage == "awaiting_reflection"
    )


def should_stop(
    state: InvestigationState,
) -> bool:

    return state.is_terminal


class MentorPreparationOutputExecutor(Executor):

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[
            Never,
            InvestigationState,
        ],
    ) -> None:

        if state.stage != "mentoring":

            raise ValueError(
                "Expected Mentor preparation state"
            )

        await ctx.yield_output(state)


def build_interactive_workflow(
    *,
    include_reflection=False,
    include_mentor=False,
):

    if include_mentor and not include_reflection:

        raise ValueError(
            "Mentor requires reflection and continuation"
        )

    curiosity = CuriosityExecutor(
        id="curiosity"
    )

    question = QuestionInteractionExecutor(
        id="question_interaction"
    )

    prediction = PredictionInteractionExecutor(
        id="prediction_interaction"
    )

    research = ResearchExecutor(
        id="research"
    )

    sensemaking = SensemakingExecutor(
        id="sensemaking"
    )

    activity = ActivityInteractionExecutor(
        id="activity_interaction"
    )

    output = SegmentOutputExecutor(
        id="segment_output"
    )

    builder = (
        WorkflowBuilder(
            start_executor=curiosity
        )

        .add_edge(
            curiosity,
            question,
        )

        .add_edge(
            question,
            prediction,
        )

        .add_edge(
            prediction,
            research,
        )

        .add_edge(
            research,
            sensemaking,

            condition=should_continue_learning,
        )

        .add_edge(
            research,
            output,

            condition=should_stop,
        )

        .add_edge(
            sensemaking,
            activity,
        )

        .add_edge(
            activity,
            sensemaking,

            condition=should_continue_learning,
        )
    )

    if not include_reflection:

        return (
            builder

            .add_edge(
                activity,
                output,

                condition=should_finish_segment,
            )

            .build()
        )

    reflection = ReflectionInteractionExecutor(
        id="reflection_interaction"
    )

    continuation = ContinuationExecutor(
        id="continuation"
    )

    continuation_interaction = (
        ContinuationInteractionExecutor(
            id="continuation_interaction"
        )
    )

    mentor_preparation = (
        MentorPreparationOutputExecutor(
            id="mentor_preparation"
        )
    )


    builder = (
        builder

        .add_edge(
            activity,
            reflection,

            condition=should_reflect,
        )

        .add_edge(
            reflection,
            continuation,
        )

        .add_edge(
            continuation,
            continuation_interaction,
        )
    )

    if not include_mentor:

        return (
            builder

            .add_edge(
                continuation_interaction,
                mentor_preparation,
            )

            .build()
        )

    mentor = MentorExecutor(
        id="mentor"
    )

    teacher = TeacherReviewExecutor(
        id="teacher_review"
    )

    return (
        builder

        .add_edge(
            continuation_interaction,
            mentor,
        )

        .add_edge(
            mentor,
            teacher,
        )

        .add_edge(
            teacher,
            output,
        )

        .build()
    )

