
from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
    response_handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.executors.student import (
    save_interaction_state,
    load_interaction_state,
)

from api.orchestration.interaction_requests import (
    ReflectionInteractionRequest,
    ContinuationInteractionRequest,
)

from api.orchestration.reflection_interactions import (
    get_reflection_view,
    submit_reflection,
)

from api.orchestration.continuation_interactions import (
    get_continuation_view,
    select_continuation,
)


class ReflectionInteractionExecutor(Executor):

    async def request_reflection(
        self,
        state,
        ctx,
        error=None,
    ):

        request = ReflectionInteractionRequest(
            investigation_id=(
                state.investigation_id
            ),

            reflection=get_reflection_view(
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

        await self.request_reflection(
            state,
            ctx,
        )

    @response_handler
    async def handle_reflection(
        self,
        original_request: ReflectionInteractionRequest,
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
                "Reflection investigation mismatch"
            )

        try:

            updated = submit_reflection(
                state,

                reflection_choice=response,
            )

        except ValueError:

            await self.request_reflection(
                state,

                ctx,

                error="Please choose one of the ideas.",
            )

            return

        await save_interaction_state(
            ctx,
            updated,
        )

        await ctx.send_message(updated)


class ContinuationInteractionExecutor(Executor):

    async def request_continuation(
        self,
        state,
        ctx,
        error=None,
    ):

        request = ContinuationInteractionRequest(
            investigation_id=(
                state.investigation_id
            ),

            continuation=get_continuation_view(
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

        await self.request_continuation(
            state,
            ctx,
        )

    @response_handler
    async def handle_continuation(
        self,
        original_request: ContinuationInteractionRequest,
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
                "Continuation investigation mismatch"
            )

        try:

            updated = select_continuation(
                state,

                selection_id=response,
            )

        except ValueError:

            await self.request_continuation(
                state,

                ctx,

                error="Please choose a question or finish.",
            )

            return

        await save_interaction_state(
            ctx,
            updated,
        )

        await ctx.send_message(updated)
