
import asyncio

from contextlib import contextmanager

from unittest.mock import patch

from api.orchestration.interactive_graph import (
    build_interactive_workflow,
)

from api.orchestration.interaction_requests import (
    QuestionSelectionRequest,
    PredictionSelectionRequest,
    ActivityInteractionRequest,
    ActivityInteractionResponse,
)

from test_curiosity_executor import (
    make_prepared_state,
    make_questions,
)

from test_research_executor import (
    make_research_evidence,
)

from test_sensemaking_executor import (
    make_initial_activity,
)

from test_adaptive_graph import (
    make_scaffold_activity,
    make_transfer_activity,
)


def get_request(result):

    requests = [
        event

        for event in result

        if event.type == "request_info"
    ]

    assert len(requests) == 1

    assert not result.get_outputs()

    return requests[0]


async def respond(
    workflow,
    event,
    response,
):

    return await workflow.run(
        responses={
            event.request_id: response,
        },
    )


async def submit_answer(
    workflow,
    event,
    selected_option_id,
):

    return await respond(
        workflow,

        event,

        ActivityInteractionResponse(
            activity_id=(
                event.data.activity["activity_id"]
            ),

            action="submit_response",

            selected_option_id=(
                selected_option_id
            ),
        ),
    )


@contextmanager
def mocked_agents(
    state,
    evidence=None,
):

    if evidence is None:

        evidence = make_research_evidence()

    activities = {
        "initial_probe": (
            make_initial_activity(state)
        ),

        "scaffolded_application": (
            make_scaffold_activity(state)
        ),

        "transfer_check": (
            make_transfer_activity(state)
        ),
    }

    def generate_activity(**kwargs):

        stage = kwargs["probe_plan"].stage

        return activities[stage]

    with (
        patch(
            "api.orchestration.executors."
            "curiosity.generate_questions",

            return_value=make_questions(),

        ) as curiosity,

        patch(
            "api.orchestration.executors."
            "research.research",

            return_value=evidence,

        ) as research,

        patch(
            "api.orchestration.executors."
            "sensemaking.generate_activity",

            side_effect=generate_activity,

        ) as sensemaking,
    ):

        yield (
            curiosity,
            research,
            sensemaking,
        )


async def reach_first_activity(
    workflow,
    state,
):

    result = await workflow.run(state)

    question = get_request(result)

    result = await respond(
        workflow,

        question,

        "question_1",
    )

    prediction = get_request(result)

    result = await respond(
        workflow,

        prediction,

        "prediction_1",
    )

    return get_request(result)


def test_workflow_pauses_for_question():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        result = await workflow.run(
            state
        )

        request = get_request(result)

        assert isinstance(
            request.data,
            QuestionSelectionRequest,
        )

        assert len(request.data.options) == 3

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        curiosity, research, sensemaking = mocks

        curiosity.assert_called_once()

        research.assert_not_called()

        sensemaking.assert_not_called()


def test_question_selection_pauses_for_prediction():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        result = await workflow.run(
            state
        )

        question = get_request(result)

        result = await respond(
            workflow,

            question,

            "question_1",
        )

        prediction = get_request(result)

        assert isinstance(
            prediction.data,
            PredictionSelectionRequest,
        )

        assert len(
            prediction.data.options
        ) == 4

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[1].assert_not_called()

        mocks[2].assert_not_called()


def test_prediction_resumes_research_and_learning():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        activity = await reach_first_activity(
            workflow,

            state,
        )

        assert isinstance(
            activity.data,

            ActivityInteractionRequest,
        )

        assert (
            activity.data.activity["activity_id"]
            == "activity_initial"
        )

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        for agent in mocks:

            agent.assert_called_once()


def test_student_request_hides_answer_key():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        request = await reach_first_activity(
            workflow,

            state,
        )

        activity = request.data.activity

        assert "answer_key" not in activity

        assert "design" not in activity

        assert "feedback_by_option" not in activity

        assert activity["hint"] is None

        assert not hasattr(
            request.data,
            "state",
        )

    with mocked_agents(state):

        asyncio.run(execute())


def test_hint_request_does_not_regenerate_activity():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        activity = await reach_first_activity(
            workflow,

            state,
        )

        result = await respond(
            workflow,

            activity,

            ActivityInteractionResponse(
                activity_id="activity_initial",

                action="request_hint",
            ),
        )

        hinted = get_request(result)

        assert (
            hinted.data.activity["activity_id"]
            == "activity_initial"
        )

        assert hinted.data.activity["hint_used"]

        assert hinted.data.activity["hint"]

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[2].assert_called_once()


def test_invalid_question_reissues_request():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        result = await workflow.run(
            state
        )

        request = get_request(result)

        result = await respond(
            workflow,

            request,

            "unknown_question",
        )

        retry = get_request(result)

        assert isinstance(
            retry.data,

            QuestionSelectionRequest,
        )

        assert retry.data.error

        assert retry.data.options == (
            request.data.options
        )

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[0].assert_called_once()

        mocks[1].assert_not_called()


def test_invalid_prediction_reissues_request():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        result = await workflow.run(
            state
        )

        question = get_request(result)

        result = await respond(
            workflow,

            question,

            "question_1",
        )

        prediction = get_request(result)

        result = await respond(
            workflow,

            prediction,

            "unknown_prediction",
        )

        retry = get_request(result)

        assert isinstance(
            retry.data,

            PredictionSelectionRequest,
        )

        assert retry.data.error

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[1].assert_not_called()


def test_invalid_answer_does_not_advance_activity():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        activity = await reach_first_activity(
            workflow,

            state,
        )

        result = await submit_answer(
            workflow,

            activity,

            "unknown_answer",
        )

        retry = get_request(result)

        assert retry.data.error

        assert (
            retry.data.activity["activity_id"]
            == "activity_initial"
        )

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[2].assert_called_once()


def test_full_interactive_scaffold_transfer_sequence():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        initial = await reach_first_activity(
            workflow,

            state,
        )

        result = await submit_answer(
            workflow,

            initial,

            "b",
        )

        scaffold = get_request(result)

        assert (
            scaffold.data.activity["activity_id"]
            == "activity_scaffold"
        )

        result = await submit_answer(
            workflow,

            scaffold,

            "a",
        )

        transfer = get_request(result)

        assert (
            transfer.data.activity["activity_id"]
            == "activity_transfer"
        )

        assert not (
            transfer.data.activity["hint_available"]
        )

        result = await submit_answer(
            workflow,

            transfer,

            "b",
        )

        outputs = result.get_outputs()

        assert len(outputs) == 1

        final = outputs[0]

        assert final.stage == (
            "awaiting_reflection"
        )

        assert final.completed_activities == 3

        assert [
            event.probe_plan.stage

            for event in final.learning_events
        ] == [
            "initial_probe",
            "scaffolded_application",
            "transfer_check",
        ]

        assert [
            event.assessment.observation.result

            for event in final.learning_events
        ] == [
            "incorrect",
            "correct",
            "correct",
        ]

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        mocks[0].assert_called_once()

        mocks[1].assert_called_once()

        assert mocks[2].call_count == 3


def test_hint_supported_answer_routes_to_scaffold():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        initial = await reach_first_activity(
            workflow,

            state,
        )

        result = await respond(
            workflow,

            initial,

            ActivityInteractionResponse(
                activity_id="activity_initial",

                action="request_hint",
            ),
        )

        hinted = get_request(result)

        result = await submit_answer(
            workflow,

            hinted,

            "a",
        )

        scaffold = get_request(result)

        assert (
            scaffold.data.activity["activity_id"]
            == "activity_scaffold"
        )

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        assert mocks[2].call_count == 2


def test_independent_transfer_rejects_hint_request():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow()

        initial = await reach_first_activity(
            workflow,

            state,
        )

        result = await submit_answer(
            workflow,

            initial,

            "a",
        )

        transfer = get_request(result)

        result = await respond(
            workflow,

            transfer,

            ActivityInteractionResponse(
                activity_id="activity_transfer",

                action="request_hint",
            ),
        )

        retry = get_request(result)

        assert retry.data.error

        assert not retry.data.activity["hint_used"]

        assert retry.data.activity["hint"] is None

        result = await submit_answer(
            workflow,

            retry,

            "b",
        )

        final = result.get_outputs()[0]

        observation = (
            final.learning_events[-1]
            .assessment.observation
        )

        assert not observation.hint_used

        assert observation.first_attempt

    with mocked_agents(state) as mocks:

        asyncio.run(execute())

        assert mocks[2].call_count == 2


def test_blocked_research_finishes_interactive_workflow():

    state = make_prepared_state()

    evidence = make_research_evidence(
        status="blocked",

        include_cards=False,
    )

    async def execute():

        workflow = build_interactive_workflow()

        result = await workflow.run(state)

        question = get_request(result)

        result = await respond(
            workflow,

            question,

            "question_1",
        )

        prediction = get_request(result)

        result = await respond(
            workflow,

            prediction,

            "unsure",
        )

        outputs = result.get_outputs()

        assert len(outputs) == 1

        assert outputs[0].stage == "blocked"

        assert outputs[0].is_terminal

    with mocked_agents(
        state,

        evidence=evidence,
    ) as mocks:

        asyncio.run(execute())

        mocks[2].assert_not_called()
