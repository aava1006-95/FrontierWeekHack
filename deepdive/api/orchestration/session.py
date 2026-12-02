
from api.orchestration.state import (
    InvestigationState,
)

from api.orchestration.persistent_graph import (
    build_persistent_workflow,
)

from api.orchestration.checkpoints import (
    create_checkpoint_storage,
)

from api.orchestration.persistence import (
    InvestigationPersistence,
)


class PersistentInvestigationSession:
    """
    Single-process session abstraction for a
    checkpoint-enabled DeepDive workflow.
    """

    def __init__(
        self,
        *,
        investigation_id: str,
        db_path=None,
        checkpoint_root=None,
    ):

        self.investigation_id = (
            investigation_id
        )

        self.persistence = (
            InvestigationPersistence(
                db_path
            )
        )

        self.storage = (
            create_checkpoint_storage(
                investigation_id=investigation_id,

                checkpoint_root=checkpoint_root,
            )
        )

        self.workflow = (
            build_persistent_workflow(
                db_path=self.persistence.db_path
            )
        )

        self.pending_request = None

        self.final_state = None

        self.initialized = False

        self.checkpoint_id = None

    @property
    def is_complete(self):

        return self.final_state is not None

    async def get_latest_checkpoint(self):

        return await self.storage.get_latest(
            workflow_name=self.workflow.name
        )

    async def capture_result(
        self,
        result,
    ):

        requests = [
            event

            for event in result

            if event.type == "request_info"
        ]

        outputs = result.get_outputs()

        if len(requests) > 1:

            raise RuntimeError(
                "Multiple pending requests are unsupported"
            )

        if len(outputs) > 1:

            raise RuntimeError(
                "Multiple workflow outputs are unsupported"
            )

        if requests and outputs:

            raise RuntimeError(
                "Workflow cannot be suspended and completed"
            )

        if not requests and not outputs:

            raise RuntimeError(
                "Workflow produced no request or output"
            )

        latest = await self.get_latest_checkpoint()

        if latest is None:

            raise RuntimeError(
                "Workflow checkpoint was not saved"
            )

        self.checkpoint_id = (
            latest.checkpoint_id
        )

        if requests:

            request = requests[0]

            if (
                request.data.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Pending request investigation mismatch"
                )

            self.pending_request = request

        else:

            final_state = outputs[0]

            if not isinstance(
                final_state,
                InvestigationState,
            ):

                raise TypeError(
                    "Unexpected workflow output type"
                )

            if (
                final_state.investigation_id
                != self.investigation_id
            ):

                raise ValueError(
                    "Final investigation mismatch"
                )

            if not final_state.is_terminal:

                raise ValueError(
                    "Final investigation is not terminal"
                )

            self.pending_request = None

            self.final_state = final_state

        self.initialized = True

        return result

    async def start(
        self,
        state: InvestigationState,
    ):

        if self.initialized:

            raise ValueError(
                "Session already initialized"
            )

        if (
            state.investigation_id
            != self.investigation_id
        ):

            raise ValueError(
                "Session investigation mismatch"
            )

        if state.stage != "prepared":

            raise ValueError(
                "Session requires prepared investigation"
            )

        latest = await self.get_latest_checkpoint()

        if latest is not None:

            raise ValueError(
                "Checkpoint already exists; restore instead"
            )

        result = await self.workflow.run(
            state,

            checkpoint_storage=self.storage,
        )

        return await self.capture_result(
            result
        )

    async def restore(self):

        if self.initialized:

            raise ValueError(
                "Session already initialized"
            )

        latest = await self.get_latest_checkpoint()

        if latest is None:

            raise ValueError(
                "No investigation checkpoint available"
            )

        result = await self.workflow.run(
            checkpoint_id=latest.checkpoint_id,

            checkpoint_storage=self.storage,
        )

        return await self.capture_result(
            result
        )

    async def respond(
        self,
        *,
        request_id: str,
        response,
    ):

        if not self.initialized:

            raise ValueError(
                "Session is not initialized"
            )

        if self.is_complete:

            raise ValueError(
                "Investigation already completed"
            )

        if self.pending_request is None:

            raise ValueError(
                "No pending interaction"
            )

        if (
            request_id
            != self.pending_request.request_id
        ):

            raise ValueError(
                "Stale or unknown request ID"
            )

        latest = await self.get_latest_checkpoint()

        if (
            latest is None

            or latest.checkpoint_id
            != self.checkpoint_id
        ):

            raise ValueError(
                "Session checkpoint is stale; restore again"
            )

        result = await self.workflow.run(
            responses={
                request_id: response,
            },

            checkpoint_storage=self.storage,
        )

        return await self.capture_result(
            result
        )
