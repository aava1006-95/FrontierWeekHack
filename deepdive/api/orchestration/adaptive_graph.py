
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

from api.orchestration.executors.curiosity import (
    CuriosityExecutor,
)

from api.orchestration.executors.research import (
    ResearchExecutor,
)

from api.orchestration.executors.sensemaking import (
    SensemakingExecutor,
)

from api.orchestration.executors.simulated_student import (
    SimulatedQuestionExecutor,
    SimulatedPredictionExecutor,
    SimulatedResponseExecutor,
)


def should_continue_learning(
    state: InvestigationState,
) -> bool:

    return (
        not state.is_terminal
        and state.stage == "learning"
    )


def should_finish_segment(
    state: InvestigationState,
) -> bool:

    return (
        state.is_terminal

        or state.stage == "awaiting_reflection"
    )


class SegmentOutputExecutor(Executor):

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[
            Never,
            InvestigationState,
        ],
    ) -> None:

        if not should_finish_segment(state):

            raise ValueError(
                "Investigation segment cannot finish "
                "from its current stage"
            )

        await ctx.yield_output(state)


def build_adaptive_test_workflow(
    *,
    question_id: str,
    prediction_id: str,
    responses: list[dict],
):
    """
    Build a synthetic investigation graph.

    Hosted agent functions must be mocked
    when executing local orchestration tests.
    """

    curiosity = CuriosityExecutor(
        id="curiosity"
    )

    question = SimulatedQuestionExecutor(
        question_id=question_id,
    )

    prediction = SimulatedPredictionExecutor(
        prediction_id=prediction_id,
    )

    research = ResearchExecutor(
        id="research"
    )

    sensemaking = SensemakingExecutor(
        id="sensemaking"
    )

    response = SimulatedResponseExecutor(
        responses=responses,
    )

    output = SegmentOutputExecutor(
        id="segment_output"
    )

    return (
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

        # Continue only when usable evidence exists.

        .add_edge(
            research,
            sensemaking,

            condition=should_continue_learning,
        )

        # Return blocked or incomplete research.

        .add_edge(
            research,
            output,

            condition=should_finish_segment,
        )

        .add_edge(
            sensemaking,
            response,
        )

        # Adaptive instructional cycle.

        .add_edge(
            response,
            sensemaking,

            condition=should_continue_learning,
        )

        # Finish when the instructional sequence ends.

        .add_edge(
            response,
            output,

            condition=should_finish_segment,
        )

        .build()
    )


async def run_adaptive_test_workflow(
    state: InvestigationState,
    *,
    question_id: str,
    prediction_id: str,
    responses: list[dict],
) -> InvestigationState:

    if state.stage != "prepared":

        raise ValueError(
            "Adaptive workflow requires prepared state"
        )

    workflow = build_adaptive_test_workflow(
        question_id=question_id,

        prediction_id=prediction_id,

        responses=responses,
    )

    result = await workflow.run(state)

    outputs = result.get_outputs()

    if len(outputs) != 1:

        raise RuntimeError(
            "Expected exactly one investigation "
            "segment output"
        )

    output = outputs[0]

    if not isinstance(
        output,
        InvestigationState,
    ):

        raise TypeError(
            "Invalid investigation output type"
        )

    return output
