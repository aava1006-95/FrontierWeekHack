import asyncio

from api.orchestration.persistence import (
    InvestigationPersistence,
)
from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
    response_handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.interaction_requests import (
    QuestionSelectionRequest,
    PredictionSelectionRequest,
    ActivityInteractionRequest,
    ActivityInteractionResponse,
)

from api.orchestration.student_interactions import (
    get_question_options,
    select_question,
    get_prediction_options,
    select_prediction,
)

from api.orchestration.activity_interactions import (
    get_activity_view,
    request_activity_hint,
    submit_activity_response,
)




INTERACTION_STATE_KEY = (
    "deepdive_interaction_state"
)


async def save_interaction_state(
    ctx,
    state: InvestigationState,
):

    ctx.set_state(
        INTERACTION_STATE_KEY,

        state.model_dump(mode="json"),
    )


async def load_interaction_state(
    ctx,
) -> InvestigationState:

    payload = ctx.get_state(
        INTERACTION_STATE_KEY
    )

    if payload is None:

        raise RuntimeError(
            "Missing interaction state"
        )

    return InvestigationState.model_validate(
        payload
    )


class QuestionInteractionExecutor(Executor):

    async def request_selection(
        self,
        state,
        ctx,
        error=None,
    ):

        request = QuestionSelectionRequest(
            investigation_id=(
                state.investigation_id
            ),

            options=get_question_options(
                state
            ),

            error=error,
        )

        await save_interaction_state(
            ctx,
            state,
        )

        await ctx.request_info(
            request,

            response_type=str,
        )

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        await self.request_selection(
            state,
            ctx,
        )

    @response_handler
    async def handle_selection(
        self,
        original_request: QuestionSelectionRequest,
        response: str,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        state = await load_interaction_state(
            ctx
        )

        if (
            state.investigation_id
            != original_request.investigation_id
        ):

            raise ValueError(
                "Question request investigation mismatch"
            )

        try:

            updated = select_question(
                state,

                question_id=response,
            )

        except ValueError:

            await self.request_selection(
                state,

                ctx,

                error="Please choose one of the questions.",
            )

            return

        await save_interaction_state(
            ctx,
            updated,
        )

        await ctx.send_message(
            updated
        )


class PredictionInteractionExecutor(Executor):

    async def request_selection(
        self,
        state,
        ctx,
        error=None,
    ):

        options = get_prediction_options(
            state
        )

        request = PredictionSelectionRequest(
            investigation_id=(
                state.investigation_id
            ),

            question=state.question.question,

            options=options,

            error=error,
        )

        await save_interaction_state(
            ctx,
            state,
        )

        await ctx.request_info(
            request,

            response_type=str,
        )

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        await self.request_selection(
            state,
            ctx,
        )

    @response_handler
    async def handle_selection(
        self,
        original_request: PredictionSelectionRequest,
        response: str,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        state = await load_interaction_state(
            ctx
        )

        if (
            state.investigation_id
            != original_request.investigation_id
        ):

            raise ValueError(
                "Prediction request investigation mismatch"
            )

        try:

            updated = select_prediction(
                state,

                prediction_id=response,
            )

        except ValueError:

            await self.request_selection(
                state,

                ctx,

                error="Please choose one of the ideas.",
            )

            return

        await save_interaction_state(
            ctx,
            updated,
        )

        await ctx.send_message(
            updated
        )


class ActivityInteractionExecutor(Executor):

    def __init__(
        self,
        *,
        id: str,
        persistence: InvestigationPersistence | None = None,
    ):

        super().__init__(
            id=id
        )

        self.persistence = persistence

    async def request_action(

        self,
        state,
        ctx,
        error=None,
    ):
        if self.persistence is not None:

            await asyncio.to_thread(
                self.persistence.synchronize,

                state,
            )
        request = ActivityInteractionRequest(
            investigation_id=(
                state.investigation_id
            ),

            activity=get_activity_view(
                state
            ),

            error=error,
        )

        await save_interaction_state(
            ctx,
            state,
        )

        await ctx.request_info(
            request,

            response_type=(
                ActivityInteractionResponse
            ),
        )

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        await self.request_action(
            state,
            ctx,
        )

    @response_handler
    async def handle_action(
        self,
        original_request: ActivityInteractionRequest,
        response: ActivityInteractionResponse,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        state = await load_interaction_state(
            ctx
        )

        if (
            state.investigation_id
            != original_request.investigation_id
        ):

            raise ValueError(
                "Activity request investigation mismatch"
            )

        if state.pending_activity is None:

            raise RuntimeError(
                "Missing pending activity"
            )

        if (
            original_request.activity["activity_id"]
            != state.pending_activity.id
        ):

            raise RuntimeError(
                "Original request activity mismatch"
            )

        if response.activity_id != state.pending_activity.id:

            await self.request_action(
                state,

                ctx,

                error="Please respond to the current activity.",
            )

            return

        if response.action == "request_hint":

            if response.selected_option_id is not None:

                await self.request_action(
                    state,

                    ctx,

                    error="Please request a clue or choose an answer.",
                )

                return

            try:

                updated = request_activity_hint(
                    state,

                    activity_id=response.activity_id,
                )

            except ValueError:

                await self.request_action(
                    state,

                    ctx,

                    error="A clue is not available for this activity.",
                )

                return

            await self.request_action(
                updated,

                ctx,
            )

            return

        if response.action == "submit_response":

            if response.selected_option_id is None:

                await self.request_action(
                    state,

                    ctx,

                    error="Please choose an answer.",
                )

                return

            try:

                updated = submit_activity_response(
                    state,

                    activity_id=response.activity_id,

                    selected_option_id=(
                        response.selected_option_id
                    ),
                )

            except ValueError:

                await self.request_action(
                    state,

                    ctx,

                    error="Please choose a valid answer.",
                )

                return

            await save_interaction_state(
                ctx,
                updated,
            )

            await ctx.send_message(
                updated
            )

            return

        await self.request_action(
            state,

            ctx,

            error="Please choose a valid action.",
        )
