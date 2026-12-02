
import asyncio

from api.orchestration.hitl_smoke_test import (
    QuestionRequest,
    build_hitl_smoke_workflow,
)


def get_requests(result):

    return [
        event

        for event in result

        if event.type == "request_info"
    ]


def test_workflow_requests_human_input():

    async def execute():

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution"
        )

        requests = get_requests(result)

        assert len(requests) == 1

        assert requests[0].request_id

        assert isinstance(
            requests[0].data,
            QuestionRequest,
        )

        assert (
            requests[0].data.topic
            == "plastic pollution"
        )

        assert len(
            requests[0].data.options
        ) == 3

    asyncio.run(execute())


def test_workflow_does_not_finish_before_response():

    async def execute():

        workflow = build_hitl_smoke_workflow()

        result = await workflow.run(
            "plastic pollution"
        )

        assert len(
            get_requests(result)
        ) == 1

        assert not result.get_outputs()

    asyncio.run(execute())


def test_workflow_resumes_after_response():

    async def execute():

        workflow = build_hitl_smoke_workflow()

        initial = await workflow.run(
            "plastic pollution"
        )

        event = get_requests(initial)[0]

        selection = event.data.options[1]

        resumed = await workflow.run(
            responses={
                event.request_id: selection,
            },
        )

        outputs = resumed.get_outputs()

        assert len(outputs) == 1

        assert outputs[0][
            "selected_question"
        ] == selection

        assert outputs[0]["status"] == (
            "completed"
        )

    asyncio.run(execute())


def test_workflow_does_not_request_again_after_resume():

    async def execute():

        workflow = build_hitl_smoke_workflow()

        initial = await workflow.run(
            "plastic pollution"
        )

        event = get_requests(initial)[0]

        resumed = await workflow.run(
            responses={
                event.request_id: (
                    event.data.options[0]
                ),
            },
        )

        assert get_requests(resumed) == []

        assert len(
            resumed.get_outputs()
        ) == 1

    asyncio.run(execute())


def test_workflow_does_not_restart(capsys):

    async def execute():

        workflow = build_hitl_smoke_workflow()

        initial = await workflow.run(
            "plastic pollution"
        )

        event = get_requests(initial)[0]

        await workflow.run(
            responses={
                event.request_id: (
                    event.data.options[2]
                ),
            },
        )

    asyncio.run(execute())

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


def test_independent_workflows_have_separate_requests():

    async def execute():

        first = build_hitl_smoke_workflow()

        second = build_hitl_smoke_workflow()

        first_result = await first.run(
            "plastic pollution"
        )

        second_result = await second.run(
            "marine biodiversity"
        )

        first_request = get_requests(
            first_result
        )[0]

        second_request = get_requests(
            second_result
        )[0]

        assert (
            first_request.data.topic
            == "plastic pollution"
        )

        assert (
            second_request.data.topic
            == "marine biodiversity"
        )

        assert (
            first_request.request_id
            != second_request.request_id
        )

        first_output = await first.run(
            responses={
                first_request.request_id: (
                    first_request.data.options[0]
                ),
            },
        )

        second_output = await second.run(
            responses={
                second_request.request_id: (
                    second_request.data.options[0]
                ),
            },
        )

        assert "plastic pollution" in (
            first_output.get_outputs()[0][
                "selected_question"
            ]
        )

        assert "marine biodiversity" in (
            second_output.get_outputs()[0][
                "selected_question"
            ]
        )

    asyncio.run(execute())

