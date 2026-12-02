
import pytest

from api.orchestration.activity_interactions import (
    get_activity_view,
    request_activity_hint,
    submit_activity_response,
)

from api.orchestration.state_updates import (
    update_state,
)

from api.orchestration.executors.sensemaking import (
    resolve_next_probe,
)

from test_sensemaking_executor import (
    generate_initial,
    make_learning_state,
)


def submit(state, option_id="a"):

    return submit_activity_response(
        state,

        activity_id=state.pending_activity.id,

        selected_option_id=option_id,
    )


def request_hint(state):

    return request_activity_hint(
        state,

        activity_id=state.pending_activity.id,
    )


def test_activity_view_contains_student_content():

    state = generate_initial()

    view = get_activity_view(state)

    assert view["activity_id"] == (
        state.pending_activity.id
    )

    assert view["material"] == state.passage

    assert view["prompt"]

    assert len(view["options"]) == 3


def test_activity_view_hides_assessment_metadata():

    view = get_activity_view(
        generate_initial()
    )

    forbidden_fields = {
        "answer_key",
        "answer_justification",
        "feedback_by_option",
        "design",
        "guidance_version",
        "probe_plan",
        "support_hypothesis",
    }

    assert not (
        forbidden_fields & set(view)
    )


def test_hint_is_hidden_before_request():

    view = get_activity_view(
        generate_initial()
    )

    assert view["hint_available"]

    assert view["hint"] is None

    assert not view["hint_used"]


def test_hint_request_records_support_usage():

    original = generate_initial()

    updated = request_hint(
        original
    )

    assert updated.pending_hint_used

    assert not original.pending_hint_used

    view = get_activity_view(
        updated
    )

    assert view["hint"] == (
        updated.pending_activity.hint
    )


def test_repeated_hint_request_is_idempotent():

    state = request_hint(
        generate_initial()
    )

    repeated = request_hint(state)

    assert repeated == state

    assert repeated.execution_trace.count(
        "student_hint_requested"
    ) == 1


def test_hint_request_does_not_create_observation():

    state = request_hint(
        generate_initial()
    )

    assert state.completed_activities == 0

    assert state.learning_events == []


def test_hint_request_rejects_wrong_activity():

    with pytest.raises(
        ValueError,
        match="Activity ID mismatch",
    ):

        request_activity_hint(
            generate_initial(),

            activity_id="wrong_activity",
        )


def test_hint_request_requires_available_hint():

    state = generate_initial()

    activity = state.pending_activity.model_copy(
        update={"hint": None}
    )

    state = update_state(
        state,

        pending_activity=activity,
    )

    with pytest.raises(
        ValueError,
        match="Hints are not available",
    ):

        request_hint(state)


def test_correct_response_creates_learning_event():

    state = submit(
        generate_initial()
    )

    assert state.completed_activities == 1

    event = state.learning_events[0]

    assert event.assessment.observation.result == (
        "correct"
    )

    assert event.assessment.observation.first_attempt


def test_incorrect_response_routes_to_scaffold():

    state = submit(
        generate_initial(),
        "b",
    )

    assert state.stage == "learning"

    assert (
        state.learning_events[0]
        .assessment.observation.result
        == "incorrect"
    )

    assert resolve_next_probe(state).stage == (
        "scaffolded_application"
    )


def test_correct_unhinted_response_routes_to_transfer():

    state = submit(
        generate_initial()
    )

    assert state.stage == "learning"

    assert resolve_next_probe(state).stage == (
        "transfer_check"
    )


def test_correct_hinted_response_routes_to_scaffold():

    state = request_hint(
        generate_initial()
    )

    result = submit(state)

    observation = (
        result.learning_events[0]
        .assessment.observation
    )

    assert observation.result == "correct"

    assert observation.hint_used

    assert resolve_next_probe(result).stage == (
        "scaffolded_application"
    )


def test_response_clears_pending_activity():

    state = submit(
        request_hint(
            generate_initial()
        )
    )

    assert state.pending_activity is None

    assert state.active_probe is None

    assert not state.pending_hint_used


def test_response_preserves_original_state():

    original = generate_initial()

    updated = submit(original)

    assert original.completed_activities == 0

    assert original.pending_activity is not None

    assert updated.completed_activities == 1


def test_unknown_answer_option_is_rejected():

    with pytest.raises(
        ValueError,
        match="Invalid answer option",
    ):

        submit(
            generate_initial(),
            "unknown",
        )


def test_wrong_activity_response_is_rejected():

    with pytest.raises(
        ValueError,
        match="Activity ID mismatch",
    ):

        submit_activity_response(
            generate_initial(),

            activity_id="wrong_activity",

            selected_option_id="a",
        )


def test_duplicate_submission_is_rejected():

    pending = generate_initial()

    activity_id = pending.pending_activity.id

    answered = submit(pending)

    with pytest.raises(
        ValueError,
        match="not awaiting an activity response",
    ):

        submit_activity_response(
            answered,

            activity_id=activity_id,

            selected_option_id="a",
        )


def test_response_requires_pending_stage():

    with pytest.raises(
        ValueError,
        match="not awaiting an activity response",
    ):

        get_activity_view(
            make_learning_state()
        )


def test_activity_budget_routes_to_reflection():

    state = generate_initial()

    plan = state.learning_plan.model_copy(
        update={
            "max_activities": 1,
        }
    )

    state = update_state(
        state,

        learning_plan=plan,
    )

    result = submit(state)

    assert result.stage == (
        "awaiting_reflection"
    )

    assert result.stop_reason == (
        "activity_limit"
    )

    assert not result.is_terminal


def test_hint_usage_requires_pending_activity():

    with pytest.raises(
        ValueError,
        match="Hint usage requires a pending activity",
    ):

        update_state(
            make_learning_state(),

            pending_hint_used=True,
        )


def test_response_records_execution_trace():

    state = submit(
        request_hint(
            generate_initial()
        )
    )

    assert state.execution_trace[-3:] == [
        "sensemaking",
        "student_hint_requested",
        "student_activity_response",
    ]


def test_activity_response_state_serialization():

    state = submit(
        request_hint(
            generate_initial()
        )
    )

    restored = type(state).model_validate_json(
        state.model_dump_json()
    )

    assert restored == state

    assert (
        restored.learning_events[0]
        .assessment.observation.hint_used
    )
