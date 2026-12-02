
import asyncio

from unittest.mock import patch

import pytest

from api.orchestration.interactive_graph import (
    build_interactive_workflow,
)

from api.orchestration.interaction_requests import (
    TeacherReviewRequest,
    TeacherReviewResponse,
)

from api.orchestration.teacher_interactions import (
    submit_teacher_review,
)

from api.orchestration.state_updates import (
    update_state,
)

from test_curiosity_executor import (
    make_prepared_state,
)

from test_mentor_executor import (
    generate_brief,
    make_mentoring_state,
    make_mentor_brief,
)

from test_interactive_graph import (
    mocked_agents,
    get_request,
    respond,
)

from test_reflection_continuation_graph import (
    reach_reflection,
    make_followup_questions,
)


def test_teacher_can_approve_guidance():

    state = generate_brief()

    updated = submit_teacher_review(
        state,

        decision="approved",
    )

    assert updated.stage == "completed"

    assert updated.is_terminal

    assert updated.teacher_review_decision == (
        "approved"
    )

    assert updated.accepted_guidance == (
        state.mentor_brief.suggested_guidance
    )


def test_teacher_can_edit_guidance():

    guidance = (
        "Use short environmental passages "
        "with unfamiliar vocabulary examples."
    )

    updated = submit_teacher_review(
        generate_brief(),

        decision="edited",

        edited_guidance=guidance,
    )

    assert updated.teacher_review_decision == (
        "edited"
    )

    assert updated.accepted_guidance == guidance

    assert updated.is_terminal


def test_teacher_can_reject_guidance():

    updated = submit_teacher_review(
        generate_brief(),

        decision="rejected",
    )

    assert updated.teacher_review_decision == (
        "rejected"
    )

    assert updated.accepted_guidance is None

    assert updated.stage == "completed"


def test_teacher_review_preserves_mentor_brief():

    state = generate_brief()

    updated = submit_teacher_review(
        state,

        decision="edited",

        edited_guidance=(
            "Practice vocabulary in short passages."
        ),
    )

    assert updated.mentor_brief == (
        state.mentor_brief
    )

    assert updated.learning_events == (
        state.learning_events
    )


def test_teacher_review_preserves_original_state():

    state = generate_brief()

    updated = submit_teacher_review(
        state,

        decision="approved",
    )

    assert state.teacher_review_decision is None

    assert state.accepted_guidance is None

    assert not state.is_terminal

    assert updated.is_terminal


def test_teacher_review_preserves_stop_reason():

    state = generate_brief()

    updated = submit_teacher_review(
        state,

        decision="approved",
    )

    assert updated.stop_reason == (
        state.stop_reason
    )


def test_unknown_teacher_decision_is_rejected():

    with pytest.raises(
        ValueError,

        match="Invalid teacher review decision",
    ):

        submit_teacher_review(
            generate_brief(),

            decision="unknown",
        )


def test_edited_guidance_is_required():

    with pytest.raises(
        ValueError,

        match="Edited guidance is required",
    ):

        submit_teacher_review(
            generate_brief(),

            decision="edited",
        )


@pytest.mark.parametrize(
    "guidance",
    [
        "",
        "   ",
        "abc",
        "x" * 501,
    ],
)
def test_invalid_edited_guidance_is_rejected(
    guidance,
):

    with pytest.raises(
        ValueError,

        match="5-500 characters",
    ):

        submit_teacher_review(
            generate_brief(),

            decision="edited",

            edited_guidance=guidance,
        )


def test_approval_cannot_silently_modify_guidance():

    with pytest.raises(
        ValueError,

        match="Use edited decision",
    ):

        submit_teacher_review(
            generate_brief(),

            decision="approved",

            edited_guidance=(
                "Different instructional guidance."
            ),
        )


def test_rejected_review_cannot_accept_guidance():

    with pytest.raises(
        ValueError,

        match="Rejected review cannot accept guidance",
    ):

        submit_teacher_review(
            generate_brief(),

            decision="rejected",

            edited_guidance=(
                "Different instructional guidance."
            ),
        )


def test_completed_review_cannot_be_repeated():

    completed = submit_teacher_review(
        generate_brief(),

        decision="approved",
    )

    with pytest.raises(
        ValueError,

        match="Investigation is terminal",
    ):

        submit_teacher_review(
            completed,

            decision="rejected",
        )


def test_state_rejects_unapproved_guidance():

    with pytest.raises(
        ValueError,

        match="Guidance requires teacher acceptance",
    ):

        update_state(
            generate_brief(),

            accepted_guidance=(
                "Practice contextual vocabulary."
            ),
        )


def test_teacher_review_requires_mentor():

    state = make_mentoring_state()

    with pytest.raises(
        ValueError,

        match="not awaiting teacher review",
    ):

        submit_teacher_review(
            state,

            decision="approved",
        )


def test_mentor_requires_reflection_configuration():

    with pytest.raises(
        ValueError,

        match="Mentor requires reflection",
    ):

        build_interactive_workflow(
            include_mentor=True,
        )


def run_teacher_graph(
    responses,
):
    """
    Execute the complete four-agent graph
    using mocked hosted agent responses.
    """

    initial_state = make_prepared_state()

    # Prepare synthetic Mentor output before
    # entering the asynchronous event loop.

    mentoring_state = make_mentoring_state()

    brief = make_mentor_brief(
        mentoring_state
    )

    async def execute():

        workflow = build_interactive_workflow(
            include_reflection=True,

            include_mentor=True,
        )

        reflection = await reach_reflection(
            workflow,

            initial_state,
        )

        result = await respond(
            workflow,

            reflection,

            "thinking_changed",
        )

        continuation = get_request(result)

        result = await respond(
            workflow,

            continuation,

            "finish",
        )

        teacher_request = get_request(result)

        assert isinstance(
            teacher_request.data,

            TeacherReviewRequest,
        )

        assert (
            teacher_request.data.review[
                "requires_teacher_approval"
            ]
        )

        assert not result.get_outputs()

        requests = [teacher_request]

        for index, response in enumerate(
            responses
        ):

            result = await respond(
                workflow,

                teacher_request,

                response,
            )

            if index < len(responses) - 1:

                teacher_request = get_request(
                    result
                )

                requests.append(
                    teacher_request
                )

        return result, requests

    with (
        mocked_agents(initial_state) as agents,

        patch(
            "api.orchestration.executors."
            "continuation.generate_questions",

            return_value=make_followup_questions(),

        ) as continuation_mock,

        patch(
            "api.orchestration.executors."
            "mentor.generate_mentor_brief",

            return_value=brief,

        ) as mentor_mock,
    ):

        result, requests = asyncio.run(
            execute()
        )

        call_counts = {
            "curiosity": agents[0].call_count,

            "research": agents[1].call_count,

            "sensemaking": agents[2].call_count,

            "continuation": (
                continuation_mock.call_count
            ),

            "mentor": mentor_mock.call_count,
        }

    return (
        result,
        requests,
        call_counts,
    )


def test_complete_graph_pauses_for_teacher():

    result, requests, counts = (
        run_teacher_graph(
            responses=[]
        )
    )

    assert not result.get_outputs()

    assert len(requests) == 1

    assert counts["mentor"] == 1


def test_complete_four_agent_workflow():

    result, _, counts = run_teacher_graph(
        responses=[
            TeacherReviewResponse(
                decision="approved"
            ),
        ]
    )

    outputs = result.get_outputs()

    assert len(outputs) == 1

    final = outputs[0]

    assert final.stage == "completed"

    assert final.terminal_status == "completed"

    assert final.completed_activities == 2

    assert final.prediction_reflection is not None

    assert final.mentor_brief is not None

    assert final.teacher_review_decision == (
        "approved"
    )

    assert final.accepted_guidance == (
        final.mentor_brief.suggested_guidance
    )

    assert counts == {
        "curiosity": 1,
        "research": 1,
        "sensemaking": 2,
        "continuation": 1,
        "mentor": 1,
    }


def test_complete_graph_accepts_edited_guidance():

    guidance = (
        "Use varied vocabulary examples "
        "from environmental reading."
    )

    result, _, counts = run_teacher_graph(
        responses=[
            TeacherReviewResponse(
                decision="edited",

                edited_guidance=guidance,
            ),
        ]
    )

    final = result.get_outputs()[0]

    assert final.teacher_review_decision == (
        "edited"
    )

    assert final.accepted_guidance == guidance

    assert counts["mentor"] == 1


def test_complete_graph_accepts_rejection():

    result, _, _ = run_teacher_graph(
        responses=[
            TeacherReviewResponse(
                decision="rejected"
            ),
        ]
    )

    final = result.get_outputs()[0]

    assert final.is_terminal

    assert final.stage == "completed"

    assert final.accepted_guidance is None

    assert final.completed_activities == 2


def test_invalid_review_does_not_regenerate_mentor():

    result, requests, counts = (
        run_teacher_graph(
            responses=[
                TeacherReviewResponse(
                    decision="edited",

                    edited_guidance="abc",
                ),

                TeacherReviewResponse(
                    decision="approved"
                ),
            ]
        )
    )

    assert len(requests) == 2

    assert requests[1].data.error

    assert (
        requests[1].data.review
        == requests[0].data.review
    )

    assert counts["mentor"] == 1

    final = result.get_outputs()[0]

    assert final.is_terminal


def test_completed_graph_serialization():

    result, _, _ = run_teacher_graph(
        responses=[
            TeacherReviewResponse(
                decision="approved"
            ),
        ]
    )

    final = result.get_outputs()[0]

    restored = type(final).model_validate_json(
        final.model_dump_json()
    )

    assert restored == final

    assert restored.accepted_guidance

    assert restored.execution_trace[-2:] == [
        "mentor",
        "teacher_review",
    ]
