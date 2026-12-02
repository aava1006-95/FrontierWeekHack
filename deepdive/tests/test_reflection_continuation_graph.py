
import asyncio

from unittest.mock import patch

import pytest

from api.orchestration.interactive_graph import (
    build_interactive_workflow,
)

from api.orchestration.interaction_requests import (
    ReflectionInteractionRequest,
    ContinuationInteractionRequest,
)

from api.orchestration.executors.continuation import (
    execute_continuation,
)

from api.orchestration.reflection_interactions import (
    submit_reflection,
)

from test_curiosity_executor import (
    make_prepared_state,
    make_questions,
)

from test_adaptive_graph import (
    execute_graph,
)

from test_interactive_graph import (
    mocked_agents,
    get_request,
    respond,
    submit_answer,
    reach_first_activity,
)


def make_followup_questions():

    questions = make_questions()

    followups = [
        "Why does plastic remain in rivers?",
        "How does plastic affect river animals?",
        "What happens to plastic over time?",
    ]

    for index, question in enumerate(
        questions.questions
    ):

        question.id = (
            f"followup_{index + 1}"
        )

        question.question = (
            followups[index]
        )

    return questions


def make_reflection_state():

    state, _, _, _ = execute_graph(
        responses=[
            {"selected_option_id": "a"},
            {"selected_option_id": "b"},
        ],
    )

    return state


async def reach_reflection(
    workflow,
    state,
):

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

    result = await submit_answer(
        workflow,

        transfer,

        "b",
    )

    return get_request(result)


def test_reflection_is_not_scored():

    state = make_reflection_state()

    result = submit_reflection(
        state,

        reflection_choice="thinking_changed",
    )

    reflection = (
        result.prediction_reflection
    )

    assert not reflection.scored

    assert (
        reflection.selected_evidence_id
        is None
    )

    assert (
        result.completed_activities
        == state.completed_activities
    )

    assert result.stage == (
        "awaiting_continuation"
    )


@pytest.mark.parametrize(
    "choice",
    [
        "thinking_unchanged",
        "thinking_changed",
        "needs_more_information",
        "still_unsure",
    ],
)
def test_all_reflection_choices_are_supported(
    choice,
):

    result = submit_reflection(
        make_reflection_state(),

        reflection_choice=choice,
    )

    assert (
        result.prediction_reflection
        .reflection_choice
        == choice
    )


def test_reflection_rejects_invalid_choice():

    with pytest.raises(
        ValueError,

        match="Invalid reflection choice",
    ):

        submit_reflection(
            make_reflection_state(),

            reflection_choice="unknown",
        )


def test_workflow_pauses_for_reflection():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,
        )

        request = await reach_reflection(
            workflow,

            state,
        )

        assert isinstance(
            request.data,
            ReflectionInteractionRequest,
        )

        view = request.data.reflection

        assert len(view["options"]) == 4

        assert view["original_prediction"]

        assert "evidence_options" not in view

    with mocked_agents(state):

        asyncio.run(execute())


def test_reflection_resumes_curiosity_continuation():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,
        )

        reflection = await reach_reflection(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            reflection,

            "thinking_changed",
        )

        request = get_request(result)

        assert isinstance(
            request.data,

            ContinuationInteractionRequest,
        )

        options = (
            request.data.continuation["options"]
        )

        assert len(options) == 4

        assert options[-1]["id"] == "finish"

    with (
        mocked_agents(state),

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            return_value=make_followup_questions(),

        ) as generator,
    ):

        asyncio.run(execute())

        generator.assert_called_once()


def test_student_can_finish_exploring():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,
        )

        reflection = await reach_reflection(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            reflection,

            "still_unsure",
        )

        continuation = get_request(result)

        result = await respond(
            workflow,

            continuation,

            "finish",
        )

        final = result.get_outputs()[0]

        assert final.stage == "mentoring"

        assert (
            final.continuation["student_decision"]
            == "finish_for_now"
        )

        assert (
            final.continuation["selected_followup"]
            is None
        )

        assert final.completed_activities == 2

    with (
        mocked_agents(state),

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            return_value=make_followup_questions(),
        ),
    ):

        asyncio.run(execute())


def test_student_can_select_followup():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,
        )

        reflection = await reach_reflection(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            reflection,

            "needs_more_information",
        )

        continuation = get_request(result)

        result = await respond(
            workflow,

            continuation,

            "continuation_2",
        )

        final = result.get_outputs()[0]

        assert final.stage == "mentoring"

        assert (
            final.continuation["student_decision"]
            == "continue_later"
        )

        selected = (
            final.continuation["selected_followup"]
        )

        assert selected["id"] == "continuation_2"

        assert selected["question"] == (
            "How does plastic affect river animals?"
        )

    with (
        mocked_agents(state) as mocks,

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            return_value=make_followup_questions(),
        ),
    ):

        asyncio.run(execute())

        mocks[1].assert_called_once()


def test_continuation_context_preserves_reflection():

    state = submit_reflection(
        make_reflection_state(),

        reflection_choice="thinking_changed",
    )

    with patch(
        "api.orchestration.executors."
        "continuation.generate_questions",

        return_value=make_followup_questions(),

    ) as generator:

        result = asyncio.run(
            execute_continuation(state)
        )

    context = generator.call_args.kwargs[
        "exploration_context"
    ]

    assert context["generation_phase"] == (
        "post_investigation"
    )

    assert (
        context["current_investigation"]
        ["student_reflection"]
        == "thinking_changed"
    )

    assert (
        result.continuation_context
        == context
    )

    assert "generation_phase" not in (
        state.exploration_context
    )


def test_continuation_failure_allows_finishing():

    state = make_prepared_state()

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,
        )

        reflection = await reach_reflection(
            workflow,
            state,
        )

        result = await respond(
            workflow,

            reflection,

            "thinking_unchanged",
        )

        continuation = get_request(result)

        options = (
            continuation.data.continuation["options"]
        )

        assert len(options) == 1

        assert options[0]["id"] == "finish"

        result = await respond(
            workflow,

            continuation,

            "finish",
        )

        final = result.get_outputs()[0]

        assert final.stage == "mentoring"

        assert final.completed_activities == 2

        assert (
            final.continuation["generation_status"]
            == "unavailable"
        )

    with (
        mocked_agents(state),

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            side_effect=RuntimeError(
                "Synthetic continuation failure"
            ),
        ),
    ):

        asyncio.run(execute())
