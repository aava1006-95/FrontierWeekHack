
import asyncio

from agent_framework import (
    Executor,
    WorkflowContext,
    handler,
)

from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.persistence import (
    InvestigationPersistence,
)


class PersistenceExecutor(Executor):
    """
    Synchronize investigation progress before
    handing execution to the next graph component.
    """

    def __init__(
        self,
        *,
        id: str,
        persistence: InvestigationPersistence,
        refresh_memory: bool = False,
    ):

        super().__init__(
            id=id
        )

        self.persistence = persistence

        self.refresh_memory = refresh_memory

    @handler
    async def process(
        self,
        state: InvestigationState,
        ctx: WorkflowContext[InvestigationState],
    ) -> None:

        print(
            f"[MEMORY] Synchronizing {state.stage}"
        )

        if self.refresh_memory:

            updated = await asyncio.to_thread(
                self.persistence.refresh_learning_memory,

                state,
            )

        else:

            result = await asyncio.to_thread(
                self.persistence.synchronize,

                state,
            )

            print(
                "[MEMORY] New observations:",
                result["new_learning_events"],
            )

            updated = state

        await ctx.send_message(
            updated
        )
