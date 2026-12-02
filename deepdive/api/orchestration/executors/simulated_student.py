
from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.student_interactions import (
    select_question,
    select_prediction,
)

from api.orchestration.activity_interactions import (
    request_activity_hint,
    submit_activity_response,
)


class SimulatedQuestionExecutor(Executor):
    """Synthetic interaction for testing only."""

    def __init__(
        self,
        *,
        question_id: str,
    ):

        super().__init__(
            id="simulated_question"
        )

        self.question_id = question_id

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        updated = select_question(
            state,

            question_id=self.question_id,
        )

        await ctx.send_message(updated)


class SimulatedPredictionExecutor(Executor):
    """Synthetic interaction for testing only."""

    def __init__(
        self,
        *,
        prediction_id: str,
    ):

        super().__init__(
            id="simulated_prediction"
        )

        self.prediction_id = prediction_id

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        updated = select_prediction(
            state,

            prediction_id=self.prediction_id,
        )

        await ctx.send_message(updated)


class SimulatedResponseExecutor(Executor):
    """Scripted responses for orchestration tests."""

    def __init__(
        self,
        *,
        responses: list[dict],
    ):

        super().__init__(
            id="simulated_response"
        )

        self.responses = [
            dict(response)
            for response in responses
        ]

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        index = state.completed_activities

        if index >= len(self.responses):

            raise ValueError(
                "No scripted student response available"
            )

        activity = state.pending_activity

        if activity is None:

            raise ValueError(
                "No activity available for simulated response"
            )

        response = self.responses[index]

        if response.get("request_hint", False):

            state = request_activity_hint(
                state,

                activity_id=activity.id,
            )

        updated = submit_activity_response(
            state,

            activity_id=activity.id,

            selected_option_id=(
                response["selected_option_id"]
            ),
        )

        await ctx.send_message(updated)
