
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
    TeacherReviewRequest,
    TeacherReviewResponse,
)

from api.orchestration.teacher_interactions import (
    get_teacher_review_view,
    submit_teacher_review,
)


class TeacherReviewExecutor(Executor):

    async def request_review(
        self,
        state,
        ctx,
        error=None,
    ):

        request = TeacherReviewRequest(
            investigation_id=(
                state.investigation_id
            ),

            review=get_teacher_review_view(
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

            response_type=TeacherReviewResponse,
        )

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        print(
            "[FRAMEWORK] Awaiting teacher review"
        )

        await self.request_review(
            state,
            ctx,
        )

    @response_handler
    async def handle_review(
        self,
        original_request: TeacherReviewRequest,
        response: TeacherReviewResponse,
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
                "Teacher review investigation mismatch"
            )

        try:

            updated = submit_teacher_review(
                state,

                decision=response.decision,

                edited_guidance=(
                    response.edited_guidance
                ),
            )

        except ValueError as error:

            await self.request_review(
                state,

                ctx,

                error=str(error),
            )

            return

        await save_interaction_state(
            ctx,
            updated,
        )

        print(
            "[FRAMEWORK] Teacher review recorded"
        )

        await ctx.send_message(
            updated
        )
