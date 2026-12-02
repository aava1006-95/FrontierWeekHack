
import asyncio

from agent_framework import (
    FileCheckpointStorage,
)

from api.orchestration.hitl_smoke_test import (
    QuestionRequest,
    build_hitl_smoke_workflow,
)


def make_checkpoint_storage(path):

    return FileCheckpointStorage(
        str(path),

        allowed_checkpoint_types=[
            (
                "api.orchestration.hitl_smoke_test"
                ":QuestionRequest"
            ),
        ],
    )


def get_request(result):

    requests = [
        event

        for event in result

        if event.type == "request_info"
    ]

    assert len(requests) == 1

    return requests[0]


def test_file_checkpoint_is_created(tmp_path):

    checkpoint_path = (
        tmp_path / "checkpoints"
    )

    async def execute():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution",

            checkpoint_storage=storage,
        )

        get_request(result)

        latest = await storage.get_latest(
            workflow_name=workflow.name
        )

        assert latest is not None

        assert latest.checkpoint_id

        assert not result.get_outputs()

    asyncio.run(execute())

    assert checkpoint_path.exists()

    assert any(
        path.is_file()

        for path in checkpoint_path.rglob("*")
    )


def test_checkpoint_can_be_loaded_by_new_storage(
    tmp_path,
):

    checkpoint_path = (
        tmp_path / "checkpoints"
    )

    async def save():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        await workflow.run(
            "plastic pollution",

            checkpoint_storage=storage,
        )

        latest = await storage.get_latest(
            workflow_name=workflow.name
        )

        assert latest is not None

        return (
            workflow.name,

            latest.checkpoint_id,
        )

    workflow_name, checkpoint_id = (
        asyncio.run(save())
    )

    async def load():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        latest = await storage.get_latest(
            workflow_name=workflow_name
        )

        assert latest is not None

        assert (
            latest.checkpoint_id
            == checkpoint_id
        )

    asyncio.run(load())


def test_new_workflow_recovers_pending_request(
    tmp_path,
):

    checkpoint_path = (
        tmp_path / "checkpoints"
    )

    async def start():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution",

            checkpoint_storage=storage,
        )

        request = get_request(result)

        latest = await storage.get_latest(
            workflow_name=workflow.name
        )

        assert latest is not None

        return (
            latest.checkpoint_id,

            request.request_id,

            request.data.options,
        )

    checkpoint_id, request_id, options = (
        asyncio.run(start())
    )

    async def restore():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        # Entirely new workflow instance.

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            checkpoint_id=checkpoint_id,

            checkpoint_storage=storage,
        )

        request = get_request(result)

        assert isinstance(
            request.data,
            QuestionRequest,
        )

        assert request.request_id == request_id

        assert request.data.options == options

        assert not result.get_outputs()

    asyncio.run(restore())


def test_recovered_workflow_accepts_response(
    tmp_path,
):

    checkpoint_path = (
        tmp_path / "checkpoints"
    )

    async def start():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution",

            checkpoint_storage=storage,
        )

        request = get_request(result)

        latest = await storage.get_latest(
            workflow_name=workflow.name
        )

        assert latest is not None

        return (
            latest.checkpoint_id,

            request.data.options[1],
        )

    checkpoint_id, selection = (
        asyncio.run(start())
    )

    async def restore():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            checkpoint_id=checkpoint_id,

            checkpoint_storage=storage,
        )

        request = get_request(result)

        resumed = await workflow.run(
            responses={
                request.request_id: selection,
            },

            checkpoint_storage=storage,
        )

        outputs = resumed.get_outputs()

        assert len(outputs) == 1

        assert outputs[0][
            "selected_question"
        ] == selection

        assert outputs[0]["status"] == (
            "completed"
        )

    asyncio.run(restore())


def test_recovery_does_not_restart_executor(
    tmp_path,
    capsys,
):

    checkpoint_path = (
        tmp_path / "checkpoints"
    )

    async def start():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution",

            checkpoint_storage=storage,
        )

        get_request(result)

        latest = await storage.get_latest(
            workflow_name=workflow.name
        )

        assert latest is not None

        return latest.checkpoint_id

    checkpoint_id = asyncio.run(
        start()
    )

    async def restore():

        storage = make_checkpoint_storage(
            checkpoint_path
        )

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            checkpoint_id=checkpoint_id,

            checkpoint_storage=storage,
        )

        request = get_request(result)

        resumed = await workflow.run(
            responses={
                request.request_id: (
                    request.data.options[0]
                ),
            },

            checkpoint_storage=storage,
        )

        assert len(
            resumed.get_outputs()
        ) == 1

    asyncio.run(restore())

    output = capsys.readouterr().out

    assert output.count(
        "[FRAMEWORK] Requesting student input"
    ) == 1

    assert output.count(
        "[FRAMEWORK] Student response received"
    ) == 1

    assert output.count(
        "[FRAMEWORK] Workflow resumed"
    ) == 1
